"""The whole run: gazebo.launch.py, the three nodes, the Gazebo window and RViz."""
import os
from pathlib import Path
import re
import tempfile

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription,
                            OpaqueFunction, RegisterEventHandler, Shutdown)
from launch.conditions import IfCondition
from launch.event_handlers import OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from micromouse_bringup.options import (check_options, gazebo_camera, motion_parameters,
                                        navigator_parameters, referee_parameters, rviz_view)
import yaml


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


def temporary_file(text, suffix):
    """Return a new file with this text and the handler that removes it when the launch ends."""
    with tempfile.NamedTemporaryFile('w', suffix=suffix, delete=False) as file:
        file.write(text)
    path = Path(file.name)
    return path, RegisterEventHandler(OnShutdown(
        on_shutdown=lambda event, context: path.unlink(missing_ok=True)))


def start_window(context):
    """Start the Gazebo window, its camera framed for the maze and robot of this run."""
    # Not `gz sim -g`: it runs this program through a shell, and a signal the launch sends on its
    # way out never reaches the window, which then stays behind.
    prefix = Path(get_package_prefix('gz_sim_vendor'))
    pattern = 'opt/gz_sim_vendor/libexec/gz/sim*/gz-sim-gui-client'
    programs = list(prefix.glob(pattern))
    if len(programs) != 1:
        raise RuntimeError(f'looked for one Gazebo window program {prefix / pattern}, '
                           f'found {len(programs)}')
    maze, robot = (LaunchConfiguration(name).perform(context) for name in ('maze', 'robot'))
    installed = prefix / 'opt/gz_sim_vendor/share/gz/gz-sim/gui/gui.config'
    # Text, not XML: the file has several root elements.
    config, found = re.subn(
        '<camera_pose>.*?</camera_pose>',
        f'<camera_pose>{gazebo_camera(maze, robot)}</camera_pose>', installed.read_text())
    if found != 1:
        raise RuntimeError(f'looked for one camera_pose in {installed}, found {found}')
    file, remove = temporary_file(config, '.config')
    return [ExecuteProcess(cmd=[str(programs[0]), '--gui-config', str(file)]), remove]


def start_rviz(context):
    """Start RViz with sim.rviz, its view framed for the maze and robot of this run."""
    maze, robot = (LaunchConfiguration(name).perform(context) for name in ('maze', 'robot'))
    share = Path(get_package_share_directory('micromouse_bringup'))
    config = yaml.safe_load((share / 'config' / 'sim.rviz').read_text())
    config['Visualization Manager']['Views']['Current'].update(rviz_view(maze, robot))
    view, remove = temporary_file(yaml.safe_dump(config), '.rviz')
    # RViz aborts under Wayland, so it alone is told to use X11.
    rviz_environment = {'QT_QPA_PLATFORM': 'xcb'} if os.environ.get('WAYLAND_DISPLAY') else {}
    return [
        ExecuteProcess(cmd=['rviz2', '-d', str(view), '--ros-args', '-p', 'use_sim_time:=true'],
                       additional_env=rviz_environment),
        remove,
    ]


def generate_launch_description():
    share = Path(get_package_share_directory('micromouse_bringup'))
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
        OpaqueFunction(function=start_window, condition=IfCondition(LaunchConfiguration('gui'))),
        OpaqueFunction(function=start_rviz, condition=IfCondition(LaunchConfiguration('rviz'))),
    ])
