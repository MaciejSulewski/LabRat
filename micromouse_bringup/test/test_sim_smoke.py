"""Gazebo without windows: the sensors answer and the wheels report too long a way."""
import math
import os
from pathlib import Path
import statistics
import time
import unittest

from ament_index_python.packages import get_package_share_directory
from gazebo_processes import gazebo_environment, processes_in
from geometry_msgs.msg import Twist
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
import launch_testing
import launch_testing.actions
from nav_msgs.msg import Odometry
import pytest
import rclpy
from sensor_msgs.msg import Imu, JointState, LaserScan
import yaml

PARTITION = f'labrat-{os.getpid()}-smoke'
ROBOT = yaml.safe_load((Path(get_package_share_directory('micromouse_description'))
                        / 'config' / 'classic.yaml').read_text())['robot']


@pytest.mark.launch_test
def generate_test_description():
    os.environ.update(gazebo_environment(PARTITION))
    launch_file = (Path(get_package_share_directory('micromouse_bringup'))
                   / 'launch' / 'gazebo.launch.py')
    return LaunchDescription([
        IncludeLaunchDescription(PythonLaunchDescriptionSource(str(launch_file)),
                                 launch_arguments={'maze': 'tiny'}.items()),
        launch_testing.actions.ReadyToTest(),
    ])


class TestSimulation(unittest.TestCase):

    def setUp(self):
        rclpy.init()
        self.node = rclpy.create_node('smoke_test')
        self.scans, self.imu, self.joints = [], [], []
        # Time stamp in nanoseconds to position, for the wheels and for the truth.
        self.odom, self.truth = {}, {}
        self.node.create_subscription(LaserScan, '/scan', self.scans.append, 10)
        self.node.create_subscription(Imu, '/imu', self.imu.append, 10)
        self.node.create_subscription(JointState, '/joint_states', self.joints.append, 10)
        for topic, positions in (('/odom', self.odom), ('/ground_truth', self.truth)):
            self.node.create_subscription(
                Odometry, topic, lambda message, positions=positions:
                positions.update([position(message)]), 100)
        self.drive = self.node.create_publisher(Twist, '/cmd_vel', 10)

    def tearDown(self):
        self.node.destroy_node()
        rclpy.shutdown()

    def spin_until(self, condition, what, seconds=60):
        end = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), end, f'no {what} within {seconds} s')
            rclpy.spin_once(self.node, timeout_sec=0.1)

    def test_sensors_and_wheel_error(self):
        self.spin_until(
            lambda: self.scans and self.imu and self.joints and self.odom and self.truth,
            'messages on every topic')
        scan = self.scans[-1]
        self.assertEqual(len(scan.ranges), 5)
        side = (ROBOT['cell_size'] - ROBOT['wall_thickness']) / 2
        self.assertAlmostEqual(scan.ranges[0], side, delta=0.02)
        self.assertAlmostEqual(scan.ranges[4], side, delta=0.02)
        self.assertEqual(scan.header.frame_id, 'lidar_link')
        self.assertEqual(sorted(self.joints[-1].name),
                         ['left_wheel_joint', 'right_wheel_joint'])
        # The start cell of tiny is (0, 0) and the robot faces north in its centre.
        x, y = self.truth[max(self.truth)]
        self.assertAlmostEqual(x, ROBOT['cell_size'] / 2, delta=0.01)
        self.assertAlmostEqual(y, ROBOT['cell_size'] / 2, delta=0.01)

        forward = Twist()
        forward.linear.x = 0.1

        def driven():
            self.drive.publish(forward)
            both = sorted(self.odom.keys() & self.truth.keys())
            return len(both) > 1 and math.dist(self.truth[both[0]], self.truth[both[-1]]) > 0.3

        self.spin_until(driven, '0.3 m of driving')
        self.drive.publish(Twist())
        # The wheels are counted at 100 Hz: the median gap between stamps is 10 ms of simulated
        # time.
        stamps = sorted(self.odom)
        gap = statistics.median(later - stamp for stamp, later in zip(stamps, stamps[1:]))
        self.assertAlmostEqual(gap / 1e9, 0.01, delta=0.001)
        both = sorted(self.odom.keys() & self.truth.keys())
        start, end = both[0], both[-1]
        wheels = math.dist(self.odom[start], self.odom[end])
        truth = math.dist(self.truth[start], self.truth[end])
        print(f'odom / ground truth = {wheels:.4f} m / {truth:.4f} m = {wheels / truth:.4f}')
        # North, not just anywhere.
        self.assertGreater(self.truth[end][1] - self.truth[start][1], 0.29)
        # Measured: without the wheel error the ratio was up to 1.0100, with it 1.0216.
        self.assertGreater(wheels / truth, 1.015)
        # More would mean that the wheels slip: a plane as floor gave up to 1.028 (T-020).
        self.assertLess(wheels / truth, 1.025)


def position(message):
    stamp = message.header.stamp
    place = message.pose.pose.position
    return stamp.sec * 10**9 + stamp.nanosec, (place.x, place.y)


@launch_testing.post_shutdown_test()
class TestShutdown(unittest.TestCase):

    def test_no_process_is_left(self):
        self.assertEqual(processes_in(PARTITION), {})
