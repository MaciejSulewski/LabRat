"""What the launch options may be, and what follows from them for the nodes."""
import math
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from micromouse_core.algorithms import algorithm_names
from micromouse_core.maze import load_maze, maze_names
import yaml


def _robot_folder():
    return Path(get_package_share_directory('micromouse_description')) / 'config'


def robot_names() -> list[str]:
    return sorted(path.stem for path in _robot_folder().glob('*.yaml'))


def check_options(maze, robot, algorithm) -> None:
    """Raise ValueError for an unknown name; algorithm is None where nothing drives."""
    options = [('maze', maze, maze_names()), ('robot', robot, robot_names())]
    if algorithm is not None:
        options.append(('algorithm', algorithm, algorithm_names()))
    for option, name, known in options:
        if name not in known:
            raise ValueError(f'unknown {option} "{name}", known {option}s: {", ".join(known)}')


def _robot_file(robot_name):
    return yaml.safe_load((_robot_folder() / f'{robot_name}.yaml').read_text())


def _goals(maze):
    goals = sorted(maze.goals)
    return {'goal_x': [x for x, _ in goals], 'goal_y': [y for _, y in goals]}


def motion_parameters(maze_name: str, robot_name: str) -> dict:
    """Return the parameters of the motion node: the start is all it learns of the maze."""
    maze = load_maze(maze_name)
    file = _robot_file(robot_name)
    sizes = {name: file['robot'][name] for name in ('cell_size', 'wall_thickness', 'lidar_x')}
    return {'use_sim_time': True, 'start_x': maze.start[0], 'start_y': maze.start[1],
            'start_heading': int(maze.start_heading), **sizes, **file['motion']}


def navigator_parameters(maze_name: str, robot_name: str, algorithm: str) -> dict:
    """Return the parameters of the navigator: of the maze only its size, start and goals."""
    maze = load_maze(maze_name)
    return {'use_sim_time': True, 'width': maze.width, 'height': maze.height,
            'start_x': maze.start[0], 'start_y': maze.start[1],
            'start_heading': int(maze.start_heading), **_goals(maze), 'algorithm': algorithm,
            'cell_size': _robot_file(robot_name)['robot']['cell_size'],
            # The longest a run may take, in simulated seconds.
            'time_limit': 600.0}


def referee_parameters(maze_name: str, robot_name: str, algorithm: str) -> dict:
    """Return the parameters of the referee."""
    maze = load_maze(maze_name)
    return {'use_sim_time': True, 'maze': maze_name, 'robot': robot_name,
            'algorithm': algorithm, 'start_x': maze.start[0], 'start_y': maze.start[1],
            **_goals(maze), 'cell_size': _robot_file(robot_name)['robot']['cell_size']}


def rviz_view(maze_name: str, robot_name: str) -> dict:
    """Return the view of sim.rviz that shows the whole maze: its middle and pixels per metre."""
    maze = load_maze(maze_name)
    cell = _robot_file(robot_name)['robot']['cell_size']
    width, height = maze.width * cell, maze.height * cell
    # 720 pixels fit into the window of sim.rviz, with a margin.
    return {'X': width / 2, 'Y': height / 2, 'Scale': 720 / max(width, height)}


def gazebo_camera(maze_name: str, robot_name: str) -> str:
    """Return the camera_pose that looks north and down at the middle of the maze."""
    maze = load_maze(maze_name)
    cell = _robot_file(robot_name)['robot']['cell_size']
    width, height = maze.width * cell, maze.height * cell
    pitch, distance = 0.9, 1.5 * max(width, height)
    y = height / 2 - distance * math.cos(pitch)
    z = distance * math.sin(pitch)
    return f'{width / 2} {y} {z} 0 {pitch} {math.pi / 2}'
