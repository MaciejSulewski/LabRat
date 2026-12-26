"""What the launch options may be, and what follows from them for the nodes."""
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


def motion_parameters(maze_name: str, robot_name: str) -> dict:
    """Return the parameters of the motion node: the start is all it learns of the maze."""
    maze = load_maze(maze_name)
    file = yaml.safe_load((_robot_folder() / f'{robot_name}.yaml').read_text())
    sizes = {name: file['robot'][name] for name in ('cell_size', 'wall_thickness', 'lidar_x')}
    return {'use_sim_time': True, 'start_x': maze.start[0], 'start_y': maze.start[1],
            'start_heading': int(maze.start_heading), **sizes, **file['motion']}
