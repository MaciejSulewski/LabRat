"""The whole run: gazebo.launch.py, the three nodes, the Gazebo window and RViz."""
import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription,
                            OpaqueFunction, Shutdown)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from micromouse_bringup.options import (check_options, motion_parameters,
                                        navigator_parameters, referee_parameters)


def check(context):
    check_options(*(LaunchConfiguration(name).perform(context)
                    for name in ('maze', 'robot', 'algorithm')))


def start_nodes(context):
    maze, robot, algorithm = (LaunchConfiguration(name).perform(context)
                              for name in ('maze', 'robot', 'algorithm'))
    nodes = {'motion': motion_parameters(maze, robot),
             'navigator': navigator_parameters(maze, robot, algorithm),
             'referee': referee_parameters(maze, robot, algorithm)}
    # A run cannot go on without any one of them.
    return [Node(package='micromouse_control', executable=name, output='screen',
                 parameters=[parameters],
                 on_exit=Shutdown(reason=f'the {name} node ended'))
            for name, parameters in nodes.items()]


def generate_launch_description():
    share = Path(get_package_share_directory('micromouse_bringup'))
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
            PythonLaunchDescriptionSource(str(share / 'launch' / 'gazebo.launch.py'))),
        OpaqueFunction(function=start_nodes),
        ExecuteProcess(cmd=['gz', 'sim', '-g'], condition=IfCondition(LaunchConfiguration('gui'))),
        ExecuteProcess(cmd=['rviz2', '-d', str(share / 'config' / 'sim.rviz'),
                            '--ros-args', '-p', 'use_sim_time:=true'],
                       additional_env=rviz_environment,
                       condition=IfCondition(LaunchConfiguration('rviz'))),
    ])
