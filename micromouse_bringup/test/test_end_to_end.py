"""The whole mission: sim.launch.py makes each mouse run tiny, without windows."""
import os
from pathlib import Path
import time
import unittest

from ament_index_python.packages import get_package_share_directory
from gazebo_processes import gazebo_environment, processes_in
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import launch_testing
import launch_testing.actions
from micromouse_core.algorithms import flood_fill
from micromouse_core.maze import load_maze
from micromouse_core.solve import solve
from micromouse_msgs.msg import RunResult
import pytest
import rclpy
from rclpy.parameter import parameter_value_to_python
from rclpy.parameter_client import AsyncParameterClient
from rclpy.qos import DurabilityPolicy, QoSProfile

TIME_LIMIT = 180


def partition(robot):
    return f'labrat-{os.getpid()}-end-to-end-{robot}'


@pytest.mark.launch_test
@launch_testing.parametrize('robot', ['classic', 'half'])
def generate_test_description(robot):
    os.environ.update(gazebo_environment(partition(robot)))
    launch_file = (Path(get_package_share_directory('micromouse_bringup'))
                   / 'launch' / 'sim.launch.py')
    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(launch_file)),
            launch_arguments={'maze': 'tiny', 'robot': robot,
                              'gui': 'false', 'rviz': 'false'}.items()),
        launch_testing.actions.ReadyToTest(),
    ])


class TestEndToEnd(unittest.TestCase):

    def setUp(self):
        self.end = time.monotonic() + TIME_LIMIT
        rclpy.init()
        self.node = rclpy.create_node('end_to_end_test')

    def tearDown(self):
        self.node.destroy_node()
        rclpy.shutdown()

    def spin_until(self, condition, what):
        while not condition():
            self.assertLess(time.monotonic(), self.end, f'no {what} within {TIME_LIMIT} s')
            rclpy.spin_once(self.node, timeout_sec=0.1)

    def test_the_run_of_tiny(self, robot):
        results = []
        self.node.create_subscription(
            RunResult, '/run_result', results.append,
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.spin_until(lambda: results, '/run_result')
        result = results[0]
        print(f'{result.outcome}: search {result.search_time:.2f} s, '
              f'speed run {result.speed_run_time:.2f} s, {result.cells_visited} cells, '
              f'path of {result.path_length} moves')
        # A launch argument that got lost would leave the default robot.
        self.assertEqual(result.robot, robot)
        self.assertEqual(result.outcome, 'FINISHED')
        self.assertGreater(result.speed_run_time, 0)
        self.assertLess(result.speed_run_time, result.search_time)
        # Only the two counts are compared, not the way itself, with a run that has exact walls and
        # exact moves.
        perfect = solve(load_maze('tiny'), flood_fill)
        self.assertEqual((result.cells_visited, result.path_length),
                         (len(perfect.visited), len(perfect.speed_path) - 1))

        self.assertEqual([info.node_name for info in
                          self.node.get_subscriptions_info_by_topic('/ground_truth')],
                         ['referee'])
        for name in ('navigator', 'motion'):
            for value in self.parameters(name):
                self.assertNotIn('tiny', str(value), name)
                self.assertNotIn('.txt', str(value), name)

    def parameters(self, node_name):
        """Return the values of all parameters of a running node."""
        client = AsyncParameterClient(self.node, node_name)
        self.spin_until(client.services_are_ready, f'parameter services of {node_name}')
        listed = client.list_parameters()
        self.spin_until(listed.done, f'parameter names of {node_name}')
        got = client.get_parameters(listed.result().result.names)
        self.spin_until(got.done, f'parameters of {node_name}')
        values = [parameter_value_to_python(value) for value in got.result().values]
        self.assertIn(True, values, 'use_sim_time')
        return values


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):

    def test_no_process_is_left(self, robot):
        self.assertEqual(processes_in(partition(robot)), {})
