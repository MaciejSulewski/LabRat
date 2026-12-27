"""
The motion node: turns a /move goal into wheel speeds, and scans into walls.

Everything runs in one thread. /imu and /odom move the pose, and each /scan runs one control
step. The action callback only waits for the future that the last control step completes.
"""
import math
import time

from geometry_msgs.msg import TransformStamped, Twist
from micromouse_control.pose import angle_between, Pose
from micromouse_control.sensing import (edge_error, front_error, side_beam_place, side_offset,
                                        side_walls, speed_at, walls_from_scan)
from micromouse_control.spin import spin
from micromouse_core.maze import Heading, STEPS, yaw_of
from micromouse_msgs.action import Move
from micromouse_msgs.msg import Walls
from nav_msgs.msg import Odometry
from rclpy.action import ActionServer, GoalResponse
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Imu, LaserScan
from tf2_ros import TransformBroadcaster

WHOLE_NUMBERS = ('start_x', 'start_y', 'start_heading')
NUMBERS = ('cell_size', 'wall_thickness', 'lidar_x', 'search_speed', 'fast_speed',
           'acceleration', 'turn_speed', 'turn_gain', 'steer_gain', 'stuck_time', 'wall_end_reach',
           'side_limit')

# A turn is done below this error (rad), a drive with no more than this left (m). What is left
# of a drive is missing from every move, so DRIVE_DONE is very small.
TURN_DONE = 0.01
DRIVE_DONE = 0.0005
# This far past the middle the mouse drives back (m).
TOO_FAR = 0.001
# The least that counts as progress, in rad and in m.
TURN_PROGRESS = 0.01
DRIVE_PROGRESS = 0.001
# speed_at is 0 at both ends of a move; this speed starts it and lets it arrive (m/s).
SLOWEST = 0.02
# Pointed further than this from the heading, the side beams do not measure the offset (rad).
SIDE_YAW_LIMIT = 0.2
# The furthest the mouse points away from the heading to get back to the line (rad).
STEER_LIMIT = 0.3
# The cells in the messages are uint8.
LARGEST_CELL = 255
# Real seconds without a message before a sensor counts as dead.
SILENCE_LIMIT = 5.0


def limit(value, largest):
    return max(-largest, min(largest, value))


def seconds(stamp):
    return Time.from_msg(stamp).nanoseconds / 1e9


def cell_after(start, heading, cells):
    dx, dy = STEPS[heading]
    return (start[0] + dx * cells, start[1] + dy * cells)


class Drive:
    """One accepted goal and how far it has come."""

    def __init__(self, goal, start, done):
        self.goal = goal
        # Completed with (success, cell) by the control step that ends the move.
        self.done = done
        self.heading = Heading(goal.request.heading)
        self.cells = goal.request.cells
        self.target = cell_after(start, self.heading, self.cells)
        self.seen_cell = start
        self.turned = False
        self.total = None
        # Told to drive backwards by the last control step.
        self.backwards = False
        # Per side beam (wall seen, place from the target along the corridor) in the last scan.
        # Empty at the start: across a turn the beams look at other walls.
        self.sides = {}
        self.start_watch()

    def start_watch(self):
        """Begin to watch the progress of a turn or a drive."""
        self.best_left = math.inf
        self.best_time = None

    def stuck(self, left, progress, now, stuck_time):
        """Tell if what is left (rad or m) has not shrunk by progress for stuck_time."""
        if self.best_left - left >= progress:
            self.best_left, self.best_time = left, now
        return now - self.best_time > stuck_time


class Motion(Node):

    def __init__(self, **options):
        super().__init__('motion', **options)
        # No defaults: a missing parameter stops the node at once.
        for name in WHOLE_NUMBERS:
            self.declare_parameter(name, Parameter.Type.INTEGER)
        for name in NUMBERS:
            self.declare_parameter(name, Parameter.Type.DOUBLE)
        self.values = {name: self.get_parameter(name).value for name in WHOLE_NUMBERS + NUMBERS}

        self.cell_size = self.values['cell_size']
        self.wall_sizes = (self.cell_size, self.values['wall_thickness'])
        self.lidar_x = self.values['lidar_x']
        # How far before and behind a border between cells a side beam sees a wall.
        self.reach = self.values['wall_thickness'] / 2 + self.values['wall_end_reach']
        # An end of a wall counts if a side beam's places in two scans are at most this far
        # apart. Further apart, after a pause, the end lies anywhere between them and the middle
        # says too little. A scan lost at full speed skips an end too: only a correction less.
        self.largest_gap = self.cell_size / 12
        self.start_cell = (self.values['start_x'], self.values['start_y'])
        self.start_heading = Heading(self.values['start_heading'])
        self.pose = Pose(*self._centre(self.start_cell), yaw_of(self.start_heading))
        self.move = None
        self.start_walls_sent = False
        self.imu_time = None
        self.odom_place = None
        self.last_heard = dict.fromkeys(('/scan', '/imu', '/odom'), time.monotonic())
        self.silent = set()

        self.speed_sender = self.create_publisher(Twist, '/cmd_vel', 10)
        self.walls_sender = self.create_publisher(Walls, '/walls', QoSProfile(
            depth=1, reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.transform_sender = TransformBroadcaster(self)
        self.create_subscription(Imu, '/imu', self._on_imu, 10)
        # Only the newest: after a pause, a step on an old scan would act on where the mouse
        # was. /imu keeps a queue, as each reading carries a part of the turn; a pause longer
        # than the queue holds loses some.
        self.create_subscription(Odometry, '/odom', self._on_odom, 1)
        self.create_subscription(LaserScan, '/scan', self._on_scan, 1)
        self.server = ActionServer(
            self, Move, '/move', self._execute, goal_callback=self._on_goal,
            handle_accepted_callback=self._on_accepted)
        # Real time: simulated time stands still when the simulation stops.
        self.create_timer(0.5, self._check_sensors, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def destroy_node(self):
        # Node does not do this; the server's own timer would outlive the clock it uses.
        # A node whose constructor was interrupted by Ctrl+C has no server yet.
        if hasattr(self, 'server'):
            self.server.destroy()
        super().destroy_node()

    # Goals

    def _on_goal(self, goal):
        reason = None
        if goal.heading > max(Heading):
            reason = f'heading {goal.heading} is not 0 to 3'
        elif self.move:
            reason = 'another move is running'
        else:
            target = cell_after(self._cell(), Heading(goal.heading), goal.cells)
            if not all(0 <= place <= LARGEST_CELL for place in target):
                reason = f'no message can carry the target cell {target}'
        if reason:
            self.get_logger().warning(f'goal rejected: {reason}')
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def _on_accepted(self, goal):
        # Set here and not in _execute, which runs later: a second goal may come in between.
        self.move = Drive(goal, self._cell(), self.executor.create_future())
        goal.execute()

    async def _execute(self, goal):
        success, cell = await self.move.done
        self.move = None
        if success:
            goal.succeed()
        else:
            goal.abort()
        return Move.Result(success=success, x=cell[0], y=cell[1])

    # Sensors

    def _on_imu(self, imu):
        self._heard('/imu')
        now = seconds(imu.header.stamp)
        if self.imu_time is not None:
            self.pose.yaw += imu.angular_velocity.z * (now - self.imu_time)
        self.imu_time = now

    def _on_odom(self, odometry):
        self._heard('/odom')
        place, rotation = odometry.pose.pose.position, odometry.pose.pose.orientation
        if self.odom_place is not None:
            # Only the distance: the heading of the odometry drifts more than the gyro.
            yaw = 2 * math.atan2(rotation.z, rotation.w)
            self.pose.advance((place.x - self.odom_place[0]) * math.cos(yaw)
                              + (place.y - self.odom_place[1]) * math.sin(yaw))
        self.odom_place = (place.x, place.y)

    def _on_scan(self, scan):
        self._heard('/scan')
        if self.imu_time is not None and self.odom_place is not None:
            if not self.start_walls_sent:
                self._send_walls(scan, self.start_cell, self.start_heading)
                self.start_walls_sent = True
            # On a silent sensor the pose is blind; _check_sensors fails the move.
            if self._moving() and not self.silent:
                self._control(scan)
        self._send_transform(scan.header.stamp)

    def _heard(self, topic):
        self.last_heard[topic] = time.monotonic()
        self.silent.discard(topic)

    def _check_sensors(self):
        now = time.monotonic()
        for topic, heard in self.last_heard.items():
            if now - heard > SILENCE_LIMIT and topic not in self.silent:
                self.silent.add(topic)
                self.get_logger().error(f'no {topic} for {SILENCE_LIMIT:.0f} s')
        if self.silent and self._moving():
            self._fail(f'no data from {", ".join(sorted(self.silent))}')

    # One control step

    def _control(self, scan):
        now = seconds(scan.header.stamp)
        if not self.move.turned:
            self._turn(now)
        # Not else: the scan that ends the turn also starts the drive.
        if self.move.turned and self._moving():
            if self.move.cells == 0:
                self._arrive(scan)
            else:
                self._drive(scan, now)
        self._send_feedback()

    def _turn(self, now):
        error = angle_between(yaw_of(self.move.heading), self.pose.yaw)
        if abs(error) < TURN_DONE:
            self.move.turned = True
            self.move.start_watch()
        elif self.move.stuck(abs(error), TURN_PROGRESS, now, self.values['stuck_time']):
            self._fail('stuck in the turn')
        else:
            self._send_speed(0.0, self._turn_rate(error))

    def _drive(self, scan, now):
        move = self.move
        target = self._centre(move.target)
        ahead = front_error(scan.ranges, *self.wall_sizes, self.lidar_x)
        left_to_go = self.pose.to_go(target, move.heading)[0]
        if ahead is not None and left_to_go - ahead > self.cell_size / 2:
            self._fail('a wall is in the way')
            return
        self._correct_pose(scan, target, ahead)
        to_go, left = self.pose.to_go(target, move.heading)
        if -TOO_FAR <= to_go <= DRIVE_DONE:
            self._arrive(scan)
        elif move.stuck(abs(to_go), DRIVE_PROGRESS, now, self.values['stuck_time']):
            self._fail('stuck in the drive')
        else:
            self._steer(to_go, left)

    def _steer(self, to_go, left):
        """Send the speeds that bring the mouse to the middle of the target cell."""
        move = self.move
        move.backwards = to_go < 0
        wanted = yaw_of(move.heading)
        if move.backwards:
            # No steering back to the line: backwards it would work the other way round.
            forward = -SLOWEST
        else:
            forward = self._forward_speed(to_go)
            wanted -= limit(self.values['steer_gain'] * left, STEER_LIMIT)
        self._send_speed(forward, self._turn_rate(angle_between(wanted, self.pose.yaw)))

    def _correct_pose(self, scan, target, ahead):
        heading = self.move.heading
        offset = side_offset(scan.ranges, *self.wall_sizes)
        yaw_error = angle_between(yaw_of(heading), self.pose.yaw)
        if offset is not None and abs(yaw_error) < SIDE_YAW_LIMIT:
            self.pose.correct_side(target, heading, offset, self.lidar_x,
                                   self.values['side_limit'])
        self._correct_edges(scan, target, yaw_error)
        if ahead is not None:
            self.pose.correct_front(target, heading, ahead)

    def _correct_edges(self, scan, target, yaw_error):
        """Correct the driven distance where a side wall began or ended since the last scan."""
        heading = self.move.heading
        axle = -self.pose.to_go(target, heading)[0]
        sides, errors = {}, []
        for index, wall in side_walls(scan.ranges, *self.wall_sizes).items():
            # yaw_error is the turn still to do, so the mouse points the other way.
            place = axle + side_beam_place(index, -yaw_error, *self.wall_sizes, self.lidar_x)
            sides[index] = (wall, place)
            before = self.move.sides.get(index)
            if before and before[0] != wall and abs(place - before[1]) <= self.largest_gap:
                # The end of the wall is between the places of the two scans.
                # Backwards, a wall that comes into view is one whose end was passed.
                begins = wall != self.move.backwards
                errors.append(edge_error((before[1] + place) / 2, begins, self.cell_size,
                                         self.reach))
        shift = sum(errors) / len(errors) if errors else 0.0
        self.pose.move_along(heading, -shift)
        # The places move with the pose, or the next end of a wall would count this error again.
        self.move.sides = {index: (wall, place - shift) for index, (wall, place) in sides.items()}

    def _forward_speed(self, to_go):
        if self.move.total is None:
            self.move.total = to_go
        fast = self.move.goal.request.fast
        top = self.values['fast_speed' if fast else 'search_speed']
        speed = speed_at(self.move.total - to_go, self.move.total, top,
                         self.values['acceleration'])
        return max(speed, min(SLOWEST, top))

    def _turn_rate(self, error):
        return limit(self.values['turn_gain'] * error, self.values['turn_speed'])

    # The end of a move

    def _moving(self):
        return self.move is not None and not self.move.done.done()

    def _arrive(self, scan):
        self._send_speed(0.0, 0.0)
        self._send_walls(scan, self.move.target, self.move.heading)
        self.move.done.set_result((True, self.move.target))

    def _fail(self, reason):
        self._send_speed(0.0, 0.0)
        self.get_logger().error(f'move failed: {reason}')
        self.move.done.set_result((False, self._cell()))

    # Places

    def _centre(self, cell):
        return ((cell[0] + 0.5) * self.cell_size, (cell[1] + 0.5) * self.cell_size)

    def _cell(self):
        """Return the cell the estimated pose is in; messages cannot carry one below 0."""
        return (max(0, math.floor(self.pose.x / self.cell_size)),
                max(0, math.floor(self.pose.y / self.cell_size)))

    # Messages

    def _send_speed(self, forward, turn):
        speed = Twist()
        speed.linear.x = forward
        speed.angular.z = turn
        self.speed_sender.publish(speed)

    def _send_walls(self, scan, cell, heading):
        walls = walls_from_scan(scan.ranges, heading, *self.wall_sizes, self.lidar_x)
        message = Walls(x=cell[0], y=cell[1], walls=[walls[side] for side in Heading])
        message.header.stamp = scan.header.stamp
        message.header.frame_id = 'map'
        self.walls_sender.publish(message)

    def _send_feedback(self):
        cell = self._cell()
        if cell != self.move.seen_cell:
            self.move.seen_cell = cell
            self.move.goal.publish_feedback(Move.Feedback(x=cell[0], y=cell[1]))

    def _send_transform(self, stamp):
        transform = TransformStamped()
        transform.header.stamp = stamp
        transform.header.frame_id = 'map'
        transform.child_frame_id = 'base_link'
        transform.transform.translation.x = self.pose.x
        transform.transform.translation.y = self.pose.y
        transform.transform.rotation.z = math.sin(self.pose.yaw / 2)
        transform.transform.rotation.w = math.cos(self.pose.yaw / 2)
        self.transform_sender.sendTransform(transform)


def main():
    spin(Motion)
