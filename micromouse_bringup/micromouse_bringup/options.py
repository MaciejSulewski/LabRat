"""The names the launch options may take, checked before anything starts."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from micromouse_core.algorithms import algorithm_names
from micromouse_core.maze import maze_names


def robot_names() -> list[str]:
    folder = Path(get_package_share_directory('micromouse_description')) / 'config'
    return sorted(path.stem for path in folder.glob('*.yaml'))


def check_options(maze, robot, algorithm) -> None:
    """Raise ValueError for an unknown name; algorithm is None where nothing drives."""
    options = [('maze', maze, maze_names()), ('robot', robot, robot_names())]
    if algorithm is not None:
        options.append(('algorithm', algorithm, algorithm_names()))
    for option, name, known in options:
        if name not in known:
            raise ValueError(f'unknown {option} "{name}", known {option}s: {", ".join(known)}')
