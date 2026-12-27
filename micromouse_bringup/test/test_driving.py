"""The motion node drives each mouse through mazes in Gazebo, one goal at a time."""
import math
import os
from pathlib import Path
import time
import unittest

from ament_index_python.packages import get_package_share_directory
from gazebo_processes import gazebo_environment, processes_in
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import launch_testing
import launch_testing.actions
from micromouse_bringup.options import motion_parameters
from micromouse_control.pose import angle_between
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, load_maze, STEPS, yaw_of
from micromouse_msgs.action import Move
from micromouse_msgs.msg import Walls
from nav_msgs.msg import Odometry
import pytest
import rclpy
from rclpy.action import ActionClient
from rclpy.qos import DurabilityPolicy, QoSProfile

N, E, S, W = Heading


def cell_by_cell(*headings):
    return [(heading, 1, False) for heading in headings]


# (heading, cells, fast). On tiny: the way to the goal cell (2, 2), two turns on the spot, a
# fast part.
TINY = [*cell_by_cell(N, N, N, E, E, E, S, S, W, W, N, E),
        (W, 0, False), (E, 0, False),
        (W, 1, False), (S, 1, False), (E, 2, True)]
# On island: long straights with no wall ahead at their end, then a turn into a side passage.
# Without the correction at the ends of side walls classic was up to 25 mm off on this route.
ISLAND = [*cell_by_cell(N, N, E, N, W, N, E, N, N, N, E),
          (S, 5, True), (E, 1, False), (W, 1, False), (S, 2, False),
          (N, 5, False), (E, 1, False)]
TIME_LIMIT = 180
# For each robot, the furthest it may end from the middle of the cell (m): with no wall ahead,
# and with one. A wall ahead corrects the wheel error, so there the mouse must end closer.
# With the correction classic was within 5 mm, without it 10 mm and more off after three cells.
# half is half the size of classic, so it gets about half the limits.
# classic on island is the run that shows a lost correction at wall ends (24 mm without it).
# In some simulations the wheels count 3.1 % too much instead of 1.8 %, from start to end (2 of
# 12 recorded, T-020). In 6 of 32 drives of half the first stop was short in the same way: their
# worst stops were 5.5 to 7.0 mm off, those of the others up to 5.0 mm.
PLACE_LIMITS = {'classic': (0.015, 0.007), 'half': (0.008, 0.004)}
YAW_LIMIT = math.radians(5)
# The truth is read this many simulated seconds after the stop, when the mouse is at rest.
SETTLED = 0.2


def partition(maze, robot):
    return f'labrat-{os.getpid()}-driving-{maze}-{robot}'


@pytest.mark.launch_test
@launch_testing.parametrize('maze_name, moves, robot', [
    ('tiny', TINY, 'classic'), ('tiny', TINY, 'half'),
    ('island', ISLAND, 'classic'), ('island', ISLAND, 'half'),
])
def generate_test_description(maze_name, moves, robot):
    os.environ.update(gazebo_environment(partition(maze_name, robot)))
    launch_file = (Path(get_package_share_directory('micromouse_bringup'))
                   / 'launch' / 'gazebo.launch.py')
    return LaunchDescription([
        IncludeLaunchDescription(PythonLaunchDescriptionSource(str(launch_file)),
                                 launch_arguments={'maze': maze_name, 'robot': robot}.items()),
        Node(package='micromouse_control', executable='motion', output='screen',
             parameters=[motion_parameters(maze_name, robot)]),
        launch_testing.actions.ReadyToTest(),
    ])


def seconds(message):
    return message.header.stamp.sec + message.header.stamp.nanosec / 1e9


class TestDriving(unittest.TestCase):

    def setUp(self):
        self.end = time.monotonic() + TIME_LIMIT
        rclpy.init()
        self.node = rclpy.create_node('driving_test')
        self.walls, self.truth = [], []
        self.node.create_subscription(
            Walls, '/walls', self.walls.append,
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.node.create_subscription(Odometry, '/ground_truth', self.truth.append, 100)
        self.client = ActionClient(self.node, Move, '/move')

    def tearDown(self):
        self.client.destroy()
        self.node.destroy_node()
        rclpy.shutdown()

    def spin_until(self, condition, what):
        while not condition():
            self.assertLess(time.monotonic(), self.end, f'no {what} within {TIME_LIMIT} s')
            rclpy.spin_once(self.node, timeout_sec=0.1)

    def test_the_way(self, maze_name, moves, robot):
        maze = load_maze(maze_name)
        parameters = motion_parameters(maze_name, robot)
        place_limit, wall_ahead_limit = PLACE_LIMITS[robot]
        # A goal can get lost before both processes know each other; /walls shows they do.
        self.spin_until(lambda: self.walls, '/walls of the start cell')
        self.check_walls(maze, maze.start, maze.start_heading)
        self.spin_until(self.client.server_is_ready, '/move')
        cell, place_errors, yaw_errors = maze.start, [], []
        for heading, cells, fast in moves:
            dx, dy = STEPS[heading]
            cell = (cell[0] + dx * cells, cell[1] + dy * cells)
            self.drive(heading, cells, fast, cell)
            self.check_walls(maze, cell, heading)
            place, yaw = self.errors(cell, heading, parameters['cell_size'])
            speed = max(truth.twist.twist.linear.x for truth in self.truth)
            print(f'{heading.name} {cells} to {cell}: {place * 1000:.1f} mm, '
                  f'{math.degrees(yaw):+.2f} degrees, up to {speed:.2f} m/s')
            self.assertLess(place, wall_ahead_limit if maze.has_wall(cell, heading)
                            else place_limit)
            self.assertLess(abs(yaw), YAW_LIMIT)
            if fast:
                self.assertGreater(speed, parameters['search_speed'])
            place_errors.append(place)
            yaw_errors.append(abs(yaw))
        print(f'largest on {maze_name} with {robot}: {max(place_errors) * 1000:.1f} mm, '
              f'{math.degrees(max(yaw_errors)):.2f} degrees')
        self.assertIn('motion', self.subscribers('/scan'))
        self.assertEqual(self.subscribers('/ground_truth'), ['driving_test'])

    def drive(self, heading, cells, fast, target):
        """Send one goal and wait until the mouse is there and at rest."""
        self.walls.clear()
        self.truth.clear()
        sent = self.client.send_goal_async(Move.Goal(heading=heading, cells=cells, fast=fast))
        self.spin_until(sent.done, 'answer to the goal')
        self.assertTrue(sent.result().accepted)
        done = sent.result().get_result_async()
        self.spin_until(done.done, 'result')
        result = done.result().result
        self.assertEqual((result.success, result.x, result.y), (True, *target))
        self.spin_until(lambda: self.walls, '/walls')
        stopped = seconds(self.walls[-1])
        self.spin_until(lambda: self.truth and seconds(self.truth[-1]) > stopped + SETTLED,
                        '/ground_truth after the move')

    def check_walls(self, maze, cell, heading):
        message = self.walls[-1]
        self.assertEqual((message.x, message.y), cell)
        expected = [Wall.WALL if maze.has_wall(cell, side) else Wall.OPEN for side in Heading]
        # Nothing looks back.
        expected[heading.opposite()] = Wall.UNKNOWN
        self.assertEqual(list(message.walls), expected)

    def errors(self, cell, heading, cell_size):
        """Return the distance to the middle of the cell and the yaw error, both true."""
        pose = self.truth[-1].pose.pose
        middle = [(index + 0.5) * cell_size for index in cell]
        yaw = 2 * math.atan2(pose.orientation.z, pose.orientation.w)
        return (math.dist(middle, (pose.position.x, pose.position.y)),
                angle_between(yaw_of(heading), yaw))

    def subscribers(self, topic):
        return [info.node_name for info in self.node.get_subscriptions_info_by_topic(topic)]


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):

    def test_no_process_is_left(self, maze_name, robot):
        self.assertEqual(processes_in(partition(maze_name, robot)), {})
