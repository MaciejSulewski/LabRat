"""The maze in a Gazebo server with the mouse in it, and its topics in ROS. Nothing drives."""
import math
from pathlib import Path
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, LogInfo, OpaqueFunction,
                            RegisterEventHandler, Shutdown)
from launch.event_handlers import OnShutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from micromouse_bringup.options import check_options
from micromouse_core.maze import Heading, load_maze
from micromouse_gazebo.world import build_world
import xacro
import yaml

YAWS = {Heading.E: 0.0, Heading.N: math.pi / 2, Heading.W: math.pi, Heading.S: -math.pi / 2}


def share(package):
    return Path(get_package_share_directory(package))


def write_world(maze, robot):
    with tempfile.NamedTemporaryFile('w', suffix='.sdf', delete=False) as file:
        file.write(build_world(maze, robot))
    return Path(file.name)


def check_spawn(event, context):
    """End the launch if the mouse was not put in: a simulation without it is of no use."""
    if event.returncode != 0 and not context.is_shutdown:
        reason = f'the mouse could not be put into the world (create exited {event.returncode})'
        return [LogInfo(msg=reason), Shutdown(reason=reason)]


def spawn_mouse(maze, robot):
    """Put the mouse in the middle of the start cell, facing the way out."""
    x, y = (str((index + 0.5) * robot['cell_size']) for index in maze.start)
    return Node(
        package='ros_gz_sim', executable='create', output='screen', on_exit=check_spawn,
        arguments=['-world', 'maze', '-topic', 'robot_description', '-name', 'micromouse',
                   '-x', x, '-y', y, '-z', str(robot['wheel_radius']),
                   '-Y', str(YAWS[maze.start_heading])])


def start(context):
    maze_name, robot_name = (
        LaunchConfiguration(name).perform(context) for name in ('maze', 'robot'))
    check_options(maze_name, robot_name, None)
    robot_file = share('micromouse_description') / 'config' / f'{robot_name}.yaml'
    robot = yaml.safe_load(robot_file.read_text())['robot']
    maze = load_maze(maze_name)
    world = write_world(maze, robot)
    description = xacro.process_file(
        str(share('micromouse_description') / 'urdf' / 'micromouse.urdf.xacro'),
        mappings={'robot_file': str(robot_file)}).toxml()
    sim_time = {'use_sim_time': True}
    return [
        # -s: server only, so that a window is a separate process. -r: do not start paused.
        # No seed option: gz sim --seed does not repeat the sensor noise between runs.
        ExecuteProcess(
            cmd=['gz', 'sim', '-s', '-r', str(world)], output='screen',
            on_exit=Shutdown(reason='the Gazebo server ended')),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[sim_time | {'robot_description': description}]),
        Node(package='ros_gz_bridge', executable='parameter_bridge', output='screen',
             parameters=[sim_time | {'config_file': str(
                 share('micromouse_gazebo') / 'config' / 'bridge.yaml')}]),
        spawn_mouse(maze, robot),
        RegisterEventHandler(OnShutdown(
            on_shutdown=lambda event, context: world.unlink(missing_ok=True))),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('maze', default_value='simple', description='Maze file name'),
        DeclareLaunchArgument('robot', default_value='classic', description='Robot name'),
        OpaqueFunction(function=start),
    ])
