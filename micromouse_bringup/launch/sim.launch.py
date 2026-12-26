"""The whole simulation: gazebo.launch.py, the motion node, the Gazebo window and RViz."""
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription,
                            OpaqueFunction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from micromouse_bringup.options import check_options, motion_parameters


def check(context):
    check_options(*(LaunchConfiguration(name).perform(context)
                    for name in ('maze', 'robot', 'algorithm')))


def start_motion(context):
    names = (LaunchConfiguration(name).perform(context) for name in ('maze', 'robot'))
    return [Node(package='micromouse_control', executable='motion', output='screen',
                 parameters=[motion_parameters(*names)])]


def generate_launch_description():
    gazebo = Path(get_package_share_directory('micromouse_bringup')) / 'launch'
    # RViz aborts under Wayland, so it alone is told to use X11.
    rviz_environment = {'QT_QPA_PLATFORM': 'xcb'} if os.environ.get('WAYLAND_DISPLAY') else {}
    return LaunchDescription([
        DeclareLaunchArgument('maze', default_value='simple', description='Maze file name'),
        DeclareLaunchArgument('robot', default_value='classic', description='Robot name'),
        DeclareLaunchArgument('algorithm', default_value='flood_fill',
                              description='Algorithm module name'),
        DeclareLaunchArgument('gui', default_value='true', description='Open the Gazebo window'),
        DeclareLaunchArgument('rviz', default_value='true', description='Open RViz'),
        # A wrong name raises here, before the included file is opened, so nothing starts.
        OpaqueFunction(function=check),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(gazebo / 'gazebo.launch.py'))),
        OpaqueFunction(function=start_motion),
        ExecuteProcess(cmd=['gz', 'sim', '-g'], condition=IfCondition(LaunchConfiguration('gui'))),
        ExecuteProcess(cmd=['rviz2', '--ros-args', '-p', 'use_sim_time:=true'],
                       additional_env=rviz_environment,
                       condition=IfCondition(LaunchConfiguration('rviz'))),
    ])
