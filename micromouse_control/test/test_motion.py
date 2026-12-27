"""The motion node against a fake robot on one executor, wheels perfect by default."""
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

# colcon runs the tests of other packages at the same time. Those use domains 1 to 100.
os.environ['ROS_DOMAIN_ID'] = '101'

from ament_index_python.packages import get_package_share_directory  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402
from micromouse_control import motion  # noqa: E402
from micromouse_control.motion import Motion  # noqa: E402
from micromouse_control.pose import angle_between, SIDE_TRUST  # noqa: E402
from micromouse_core.known_maze import Wall  # noqa: E402
from micromouse_core.maze import Heading, yaw_of  # noqa: E402
from micromouse_msgs.action import Move  # noqa: E402
from micromouse_msgs.msg import Walls  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
import pytest  # noqa: E402
from rcl_interfaces.msg import Log  # noqa: E402
import rclpy  # noqa: E402
from rclpy.action import ActionClient  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.node import Node  # noqa: E402
from rclpy.parameter import Parameter  # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile  # noqa: E402
from rclpy.time import Time  # noqa: E402
from sensor_msgs.msg import Imu, LaserScan  # noqa: E402
from tf2_msgs.msg import TFMessage  # noqa: E402
import yaml  # noqa: E402

CONFIG = yaml.safe_load((Path(get_package_share_directory('micromouse_description'))
                         / 'config' / 'classic.yaml').read_text())
PARAMETERS = {'start_x': 0, 'start_y': 0, 'start_heading': int(Heading.N), **CONFIG['motion'],
              **{name: CONFIG['robot'][name]
                 for name in ('cell_size', 'wall_thickness', 'lidar_x')}}
PERIOD = 0.02
LATCHED = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
# Walls left and right of the mouse, nothing ahead.
CORRIDOR = [0.084, math.inf, math.inf, math.inf, 0.084]
CORRIDOR_NORTH = [Wall.OPEN, Wall.WALL, Wall.UNKNOWN, Wall.WALL]


class FakeRobot(Node):

    def __init__(self):
        super().__init__('fake_robot')
        self.x, self.y, self.yaw = 0.09, 0.09, math.pi / 2
        self.stamp = 1.0
        self.time_scale = 1.0
        self.frozen = False
        self.silent = set()
        self.ranges = lambda: CORRIDOR
        # The wheels count this many times the true distance.
        self.odom_scale = 1.0
        self.speeds = [(0.0, 0.0)]
        self.walls, self.speeds_at_walls = [], []
        self.transforms, self.errors, self.feedback = [], [], []
        self.senders = {'/scan': self.create_publisher(LaserScan, '/scan', 10),
                        '/imu': self.create_publisher(Imu, '/imu', 10),
                        '/odom': self.create_publisher(Odometry, '/odom', 10)}
        self.create_subscription(Twist, '/cmd_vel', self.on_speed, 10)
        self.create_subscription(Walls, '/walls', self.on_walls, LATCHED)
        self.create_subscription(TFMessage, '/tf', self.on_transform, 10)
        self.create_subscription(Log, '/rosout', self.on_log, 100)
        self.client = ActionClient(self, Move, '/move')
        self.create_timer(PERIOD, self.tick)

    def on_speed(self, speed):
        self.speeds.append((speed.linear.x, speed.angular.z))

    def on_walls(self, walls):
        self.walls.append(walls)
        self.speeds_at_walls.append(self.speeds[-1])

    def on_transform(self, message):
        self.transforms.extend(message.transforms)

    def on_log(self, log):
        if log.level >= 40:
            self.errors.append(log.msg)

    def tick(self):
        duration = PERIOD * self.time_scale
        self.stamp += duration
        speed, turn = (0.0, 0.0) if self.frozen else self.speeds[-1]
        self.yaw += turn * duration
        self.x += speed * duration * math.cos(self.yaw)
        self.y += speed * duration * math.sin(self.yaw)
        imu = Imu()
        imu.angular_velocity.z = turn
        self.send('/imu', imu)
        self.send('/odom', self.odometry())
        self.send('/scan', LaserScan(ranges=self.ranges()))

    def odometry(self):
        """Return the pose in a frame that begins at the start, looking along its x."""
        odometry = Odometry()
        odometry.pose.pose.position.x = self.odom_scale * (self.y - 0.09)
        odometry.pose.pose.position.y = self.odom_scale * (0.09 - self.x)
        yaw = self.yaw - math.pi / 2
        odometry.pose.pose.orientation.z = math.sin(yaw / 2)
        odometry.pose.pose.orientation.w = math.cos(yaw / 2)
        return odometry

    def send(self, topic, message):
        message.header.stamp = Time(seconds=self.stamp).to_msg()
        if topic not in self.silent:
            self.senders[topic].publish(message)

    def spin_until(self, condition, limit):
        end = time.monotonic() + limit
        while not condition():
            if time.monotonic() > end:
                return False
            self.executor.spin_once(timeout_sec=0.05)
        return True

    def send_goal(self, heading, cells):
        assert self.spin_until(self.client.server_is_ready, 5)
        goal = Move.Goal(heading=heading, cells=cells)
        sent = self.client.send_goal_async(
            goal, lambda message: self.feedback.append((message.feedback.x, message.feedback.y)))
        assert self.spin_until(sent.done, 5)
        return sent.result()

    def start_move(self, heading, cells):
        goal = self.send_goal(heading, cells)
        assert goal.accepted
        return goal.get_result_async()

    def finish(self, move, limit=5):
        """Return (success, x, y) and take in what is still on its way."""
        assert self.spin_until(move.done, limit)
        self.spin_until(lambda: False, 0.2)
        result = move.result().result
        return result.success, result.x, result.y

    def cells_with_walls(self):
        return [(walls.x, walls.y) for walls in self.walls]


@pytest.fixture
def robot():
    """Return the fake robot; no motion node runs yet."""
    with rclpy.init():
        executor = SingleThreadedExecutor()
        fake = FakeRobot()
        executor.add_node(fake)
        yield fake
        nodes = executor.get_nodes()
        # First the executor: it still holds the timers of the nodes.
        executor.shutdown()
        for node in nodes:
            node.destroy_node()


@pytest.fixture
def mouse(robot):
    """Return the fake robot with the motion node on the same executor."""
    robot.executor.add_node(Motion(parameter_overrides=[
        Parameter(name, value=value) for name, value in PARAMETERS.items()]))
    return robot


def test_start_walls_arrive_before_any_goal_and_for_a_late_subscriber(mouse):
    assert mouse.spin_until(lambda: mouse.walls, 5)
    late = []
    mouse.create_subscription(Walls, '/walls', late.append, LATCHED)
    assert mouse.spin_until(lambda: late, 5)
    assert mouse.walls == late
    assert (late[0].x, late[0].y, list(late[0].walls)) == (0, 0, CORRIDOR_NORTH)


def test_start_walls_wait_for_all_sensors(mouse):
    mouse.silent = {'/imu'}
    assert not mouse.spin_until(lambda: mouse.walls, 1)
    mouse.silent = {'/odom'}
    assert mouse.spin_until(lambda: mouse.transforms, 5)
    assert not mouse.walls


def test_one_cell_north(mouse):
    events = []
    assert mouse.spin_until(lambda: mouse.walls, 5)
    mouse.create_subscription(Walls, '/walls', lambda walls: events.append(walls.y), 10)
    move = mouse.start_move(Heading.N, 1)
    move.add_done_callback(lambda _: events.append('result'))
    assert mouse.finish(move) == (True, 0, 1)
    assert events == [1, 'result']
    assert mouse.cells_with_walls() == [(0, 0), (0, 1)]
    assert list(mouse.walls[-1].walls) == CORRIDOR_NORTH
    # The mouse was told to stop before the walls went out, and stays stopped.
    assert mouse.speeds_at_walls[-1] == mouse.speeds[-1] == (0.0, 0.0)
    assert mouse.feedback == [(0, 1)]
    assert (mouse.x, mouse.y) == pytest.approx((0.09, 0.27), abs=0.001)
    assert max(speed for speed, _ in mouse.speeds) <= CONFIG['motion']['search_speed']


def test_transform_is_the_pose_at_the_scan(mouse):
    assert mouse.finish(mouse.start_move(Heading.N, 1))[0]
    # The mouse stands still, so its pose at any later scan is where it is now.
    transform = mouse.transforms[-1]
    assert (transform.header.frame_id, transform.child_frame_id) == ('map', 'base_link')
    place, rotation = transform.transform.translation, transform.transform.rotation
    assert (place.x, place.y) == pytest.approx((mouse.x, mouse.y), abs=0.002)
    assert 2 * math.atan2(rotation.z, rotation.w) == pytest.approx(mouse.yaw, abs=0.01)
    ticks = (Time.from_msg(transform.header.stamp).nanoseconds / 1e9 - 1.0) / PERIOD
    assert ticks == pytest.approx(round(ticks), abs=1e-3)


def test_turn_only_keeps_the_cell(mouse):
    assert mouse.finish(mouse.start_move(Heading.S, 0)) == (True, 0, 0)
    assert abs(angle_between(yaw_of(Heading.S), mouse.yaw)) < 0.02
    assert (mouse.x, mouse.y) == (0.09, 0.09)
    assert list(mouse.walls[-1].walls) == [Wall.UNKNOWN, Wall.WALL, Wall.OPEN, Wall.WALL]


@pytest.mark.parametrize('heading, cells', [(Heading.N, 1), (Heading.S, 0)])
def test_a_stuck_mouse_gives_up(mouse, heading, cells):
    mouse.frozen = True
    assert mouse.spin_until(lambda: mouse.walls, 5)
    move = mouse.start_move(heading, cells)
    assert mouse.spin_until(lambda: any(mouse.speeds[-1]), 5)
    start = mouse.stamp
    assert mouse.spin_until(move.done, 10)
    assert 2.9 < mouse.stamp - start < 3.5
    assert mouse.finish(move) == (False, 0, 0)
    assert mouse.speeds[-1] == (0.0, 0.0)
    assert mouse.cells_with_walls() == [(0, 0)]


def test_a_slow_simulation_is_not_stuck(mouse):
    mouse.frozen = True
    mouse.time_scale = 0.1
    move = mouse.start_move(Heading.N, 1)
    assert not mouse.spin_until(move.done, 5)
    assert any(mouse.speeds[-1])


def test_a_wall_in_the_way_fails_at_once(mouse):
    mouse.ranges = lambda: [0.084, math.inf, 0.039, math.inf, 0.084]
    assert mouse.finish(mouse.start_move(Heading.N, 1), 2) == (False, 0, 0)
    assert max(speed for speed, _ in mouse.speeds) == 0.0
    assert mouse.speeds[-1] == (0.0, 0.0)
    assert mouse.cells_with_walls() == [(0, 0)]


def test_silent_sensors_are_named_once(mouse):
    topics = ['/scan', '/imu', '/odom']
    mouse.silent = set(topics)
    assert mouse.spin_until(lambda: len(mouse.errors) >= 3, 7)
    mouse.spin_until(lambda: False, 1.5)
    assert [sum(topic in error for error in mouse.errors) for topic in topics] == [1, 1, 1]


@pytest.mark.parametrize('topic', ['/scan', '/imu', '/odom'])
def test_a_sensor_lost_on_the_way_stops_the_mouse(mouse, topic):
    move = mouse.start_move(Heading.N, 20)
    assert mouse.spin_until(lambda: mouse.speeds[-1][0] > 0.2, 5)
    mouse.silent = {topic}
    success, _, _ = mouse.finish(move, 7)
    assert not success
    assert mouse.speeds[-1] == (0.0, 0.0)


def test_a_goal_given_while_a_sensor_is_silent_never_moves(mouse):
    assert mouse.spin_until(lambda: mouse.walls, 5)
    mouse.silent = {'/imu'}
    assert mouse.spin_until(lambda: mouse.errors, 7)
    before = len(mouse.speeds)
    assert mouse.finish(mouse.start_move(Heading.S, 0)) == (False, 0, 0)
    assert set(mouse.speeds[before:]) == {(0.0, 0.0)}


def test_bad_goals_do_not_disturb_the_move(mouse):
    move = mouse.start_move(Heading.N, 1)
    assert not mouse.send_goal(Heading.S, 1).accepted
    assert not move.done()
    assert mouse.finish(move) == (True, 0, 1)
    assert not mouse.send_goal(4, 0).accepted
    # From (0, 1) these end at y -1 and y 256, which no message can carry.
    assert not mouse.send_goal(Heading.S, 2).accepted
    assert not mouse.send_goal(Heading.N, 255).accepted
    assert mouse.finish(mouse.start_move(Heading.N, 1)) == (True, 0, 2)


def right_wall_beside_every_second_cell(mouse):
    """Return the scan of a mouse facing north: a right wall beside cells 1, 3 and 5."""
    sensor = mouse.y + CONFIG['robot']['lidar_x']
    # The beam sees a wall 16 mm past the borders of its cell.
    wall = any(cell * 0.18 - 0.016 < sensor < (cell + 1) * 0.18 + 0.016 for cell in (1, 3, 5))
    return [0.084 if wall else math.inf, math.inf, math.inf, math.inf, math.inf]


def drive_past_the_middle(mouse, ticks):
    """Drive one cell north, motion held up near the end for this many scans."""
    move = mouse.start_move(Heading.N, 1)
    assert mouse.spin_until(lambda: mouse.y > 0.255, 5)
    # Ticks without spinning: the robot drives on and its messages queue up.
    for _ in range(ticks):
        mouse.tick()
    # Or the test shows nothing.
    assert mouse.y > 0.29
    return move


@pytest.mark.parametrize('wall_ahead', [False, True])
def test_a_pause_near_the_end_is_driven_back(mouse, wall_ahead):
    if wall_ahead:
        # The face of the wall is at 0.354, the sensor 45 mm ahead of the axle.
        mouse.ranges = lambda: [0.084, math.inf, 0.354 - 0.045 - mouse.y, math.inf, 0.084]
    move = drive_past_the_middle(mouse, 15)
    assert mouse.finish(move) == (True, 0, 1)
    assert mouse.y == pytest.approx(0.27, abs=0.002)
    assert mouse.speeds[-1] == (0.0, 0.0)


def test_too_far_to_come_back_fails(mouse):
    move = drive_past_the_middle(mouse, 60)
    assert not mouse.finish(move, 10)[0]
    assert mouse.speeds[-1] == (0.0, 0.0)


def test_only_the_newest_scan_and_odometry_count_after_a_pause(mouse):
    mouse.start_move(Heading.N, 5)
    assert mouse.spin_until(lambda: mouse.speeds[-1][0] > 0.2, 5)
    before = mouse.stamp
    for _ in range(8):
        mouse.tick()
    newest, there = mouse.stamp, mouse.y

    def after_the_pause():
        return [transform for transform in mouse.transforms
                if Time.from_msg(transform.header.stamp).nanoseconds / 1e9 > before + PERIOD / 2]

    assert mouse.spin_until(after_the_pause, 5)
    first = after_the_pause()[0]
    # motion sends one transform per scan it takes, with the pose it has then.
    assert Time.from_msg(first.header.stamp).nanoseconds / 1e9 > newest - PERIOD / 2
    assert first.transform.translation.y > there - 0.002


def test_ends_of_side_walls_correct_the_distance(mouse):
    # Without the correction the mouse stops 50 mm short.
    mouse.odom_scale = 1.05
    mouse.ranges = lambda: right_wall_beside_every_second_cell(mouse)
    assert mouse.finish(mouse.start_move(Heading.N, 6), 10) == (True, 0, 6)
    assert (mouse.x, mouse.y) == pytest.approx((0.09, 1.17), abs=0.008)


@pytest.mark.parametrize('at', [0.32, 0.36])
def test_a_wall_end_passed_during_a_pause_is_not_used(mouse, at):
    mouse.ranges = lambda: right_wall_beside_every_second_cell(mouse)
    move = mouse.start_move(Heading.N, 2)
    # motion is held up while the sensor, ahead of the axle, passes the end of a wall.
    assert mouse.spin_until(lambda: mouse.y > at - CONFIG['robot']['lidar_x'], 5)
    for _ in range(15):
        mouse.tick()
    assert mouse.finish(move) == (True, 0, 2)
    assert mouse.y == pytest.approx(0.45, abs=0.004)


def test_a_change_across_a_turn_is_no_end_of_a_wall(mouse):
    # A right wall while the mouse faces north, none while it faces east.
    mouse.ranges = lambda: [0.084 if mouse.yaw > 1.0 else math.inf, *[math.inf] * 4]
    assert mouse.finish(mouse.start_move(Heading.N, 1)) == (True, 0, 1)
    assert mouse.finish(mouse.start_move(Heading.E, 1)) == (True, 1, 1)
    assert (mouse.x, mouse.y) == pytest.approx((0.27, 0.27), abs=0.004)


def scan_north(node, to_go, right, left):
    """Let the node take in a scan, to_go metres before a target; return what is left then."""
    target = (0.09, 0.27)
    if to_go is not None:
        node.pose.y = target[1] - to_go
    wall = {True: 0.084, False: math.inf}
    ranges = [wall[right], math.inf, math.inf, math.inf, wall[left]]
    node._correct_edges(LaserScan(ranges=ranges), target, 0.0)
    return target[1] - node.pose.y


# A wall is last seen at -0.074 from the target, the sensor is 0.045 ahead of the axle.
@pytest.mark.parametrize('lefts, left_to_go', [
    # Both walls end in one scan, 10 mm later than expected: moved back once, not twice.
    ((True, False), 0.114),
    # The left one a scan later, the mouse not moved: the last scan has moved with the pose,
    # so this edge is 5 mm off and not 10 mm.
    ((True, True, False), 0.119),
])
def test_two_ends_of_walls(mouse, lefts, left_to_go):
    node = next(node for node in mouse.executor.get_nodes() if node.get_name() == 'motion')
    node.move = SimpleNamespace(heading=Heading.N, sides={}, backwards=False)
    scan_north(node, 0.114, True, lefts[0])
    result = scan_north(node, 0.104, False, lefts[1])
    for left in lefts[2:]:
        result = scan_north(node, None, False, left)
    node.move = None
    assert result == pytest.approx(left_to_go)


def test_an_end_of_a_wall_passed_backwards(mouse):
    node = next(node for node in mouse.executor.get_nodes() if node.get_name() == 'motion')
    node.move = SimpleNamespace(heading=Heading.N, sides={}, backwards=True)
    # Backwards, a wall that comes into view is one whose end was passed: it is last seen at
    # -0.074, here found between -0.074 and -0.084, so 5 mm off.
    scan_north(node, 0.119, False, False)
    result = scan_north(node, 0.129, True, False)
    node.move = None
    assert result == pytest.approx(0.124)


@pytest.mark.parametrize('side_limit', [0.002, 0.005])
def test_the_side_limit_of_the_parameters_reaches_the_pose(robot, side_limit):
    values = {**PARAMETERS, 'side_limit': side_limit}
    node = Motion(parameter_overrides=[
        Parameter(name, value=value) for name, value in values.items()])
    robot.executor.add_node(node)
    node.move = SimpleNamespace(heading=Heading.N, sides={}, backwards=False)
    # A right wall 50 mm further off than from the middle: far more than either limit.
    scan = LaserScan(ranges=[0.134, math.inf, math.inf, math.inf, math.inf])
    node._correct_pose(scan, (0.09, 0.27), None)
    node.move = None
    assert 0.09 - node.pose.x == pytest.approx(SIDE_TRUST * side_limit)


def side_walls_around(mouse):
    """Return the scan of a mouse facing about north in a corridor, from where it truly is."""
    sensor = mouse.x + CONFIG['robot']['lidar_x'] * math.cos(mouse.yaw)
    return [0.174 - sensor, math.inf, math.inf, math.inf, sensor - 0.006]


def test_a_mouse_beside_the_centre_line_drives_back_to_it(mouse):
    node = next(node for node in mouse.executor.get_nodes() if node.get_name() == 'motion')
    # motion knows where the mouse is, so the walls correct nothing and only the steering acts.
    mouse.x = node.pose.x = 0.11
    mouse.ranges = lambda: side_walls_around(mouse)
    assert mouse.finish(mouse.start_move(Heading.N, 2), 10) == (True, 0, 2)
    assert mouse.x == pytest.approx(0.09, abs=0.003)


def test_ctrl_c_ends_without_a_traceback(robot):
    options = [option for name, value in PARAMETERS.items()
               for option in ('-p', f'{name}:={value}')]
    process = subprocess.Popen(
        [sys.executable, '-c', 'from micromouse_control.motion import main; main()',
         '--ros-args', *options], stderr=subprocess.PIPE, text=True)
    try:
        # A goal can get lost before both processes know each other; /walls shows they do.
        assert robot.spin_until(lambda: robot.walls, 10)
        # In the middle of a move, so that a callback is waiting.
        robot.start_move(Heading.N, 20)
        assert robot.spin_until(lambda: robot.speeds[-1][0] > 0.2, 5)
        process.send_signal(signal.SIGINT)
        errors = process.communicate(timeout=10)[1]
    finally:
        process.kill()
    assert process.returncode == 0
    assert 'Traceback' not in errors and 'Warning' not in errors


@pytest.fixture
def sigint_handler():
    """Put back the handler of Ctrl+C that main(), run in this process, leaves behind."""
    before = signal.getsignal(signal.SIGINT)
    yield
    signal.signal(signal.SIGINT, before)


@pytest.mark.parametrize('stopped', [True, False])
def test_only_an_error_of_the_shutdown_is_ignored(monkeypatch, sigint_handler, stopped):
    # What rclpy raised in Gazebo runs when Ctrl+C came while it took a message.
    def spin(node):
        if stopped:
            rclpy.shutdown()
        raise RuntimeError('Unable to convert call argument')

    monkeypatch.setattr(motion, 'Motion', lambda: None)
    monkeypatch.setattr(rclpy, 'spin', spin)
    if stopped:
        motion.main()
    else:
        with pytest.raises(RuntimeError):
            motion.main()


def test_the_first_ctrl_c_raises_nothing_and_the_second_does(monkeypatch, sigint_handler):
    # A KeyboardInterrupt while rclpy builds a Task ends in a traceback from its __del__.
    went_on = []

    def spin(node):
        signal.raise_signal(signal.SIGINT)
        went_on.append('after the first')
        end = time.monotonic() + 5
        while rclpy.ok() and time.monotonic() < end:
            time.sleep(0.01)
        went_on.append(rclpy.ok())
        signal.raise_signal(signal.SIGINT)
        went_on.append('after the second')

    monkeypatch.setattr(motion, 'Motion', lambda: None)
    monkeypatch.setattr(rclpy, 'spin', spin)
    motion.main()
    assert went_on == ['after the first', False]


def test_ctrl_c_during_init_ends_before_a_node_is_made(monkeypatch, sigint_handler):
    # rclpy installs its handler only at the end of init: this Ctrl+C is Python's to raise.
    made = []
    init = rclpy.init

    def interrupted_init():
        signal.raise_signal(signal.SIGINT)
        return init()

    monkeypatch.setattr(rclpy, 'init', interrupted_init)
    monkeypatch.setattr(motion, 'Motion', lambda: made.append(True))
    monkeypatch.setattr(rclpy, 'spin', lambda node: None)
    motion.main()
    assert not made


def test_ctrl_c_in_the_constructor_ends_it_there(monkeypatch, sigint_handler):
    went_on = []

    def node():
        signal.raise_signal(signal.SIGINT)
        went_on.append(True)

    monkeypatch.setattr(motion, 'Motion', node)
    monkeypatch.setattr(rclpy, 'spin', lambda node: None)
    motion.main()
    assert not went_on


def test_ctrl_c_as_the_action_server_is_made_ends_without_an_error(monkeypatch, sigint_handler):
    values = [Parameter(name, value=value) for name, value in PARAMETERS.items()]
    monkeypatch.setattr(motion, 'Motion', lambda: Motion(parameter_overrides=values))
    monkeypatch.setattr(motion, 'ActionServer',
                        lambda *args, **options: signal.raise_signal(signal.SIGINT))
    # Without it a main() that goes on would spin for ever.
    monkeypatch.setattr(rclpy, 'spin', lambda node: None)
    motion.main()
