"""Run an algorithm on a perfect grid, without Gazebo, and print what it did."""
import argparse
import sys

from micromouse_core.algorithms import algorithm_names, load_algorithm
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, load_maze, Maze, maze_names, neighbour
from micromouse_core.mission import Mission, Phase


def solve(maze: Maze, algorithm) -> Mission:
    """Drive a mission through the maze with exact walls and exact moves."""
    mission = Mission(algorithm, maze.width, maze.height, maze.start, maze.start_heading,
                      maze.goals)
    # A wall follower that has been in every cell with every heading can only repeat itself.
    limit = 4 * maze.width * maze.height
    phase, moves = None, 0
    while True:
        mission.sense({side: Wall.WALL if maze.has_wall(mission.cell, side) else Wall.OPEN
                       for side in Heading})
        move = mission.next_move()
        if move is None:
            return mission
        if mission.phase != phase:
            phase, moves = mission.phase, 0
        if moves == limit:
            mission.stop(Phase.TIMEOUT)
            return mission
        moves += 1
        cell = mission.cell
        for _ in range(move.cells):
            cell = neighbour(cell, move.heading)
        mission.arrived(cell, move.heading)


def draw(maze: Maze, path: list) -> str:
    """Return the maze in the file format, with the cells of the path marked."""
    lines = []
    for y in reversed(range(maze.height)):
        north = ('---' if maze.has_wall((x, y), Heading.N) else '   ' for x in range(maze.width))
        lines.append('o' + 'o'.join(north) + 'o')
        row = ''
        for x in range(maze.width):
            cell = (x, y)
            mark = ('S' if cell == maze.start else 'G' if cell in maze.goals
                    else '*' if cell in path else ' ')
            row += ('|' if maze.has_wall(cell, Heading.W) else ' ') + f' {mark} '
        lines.append(row + ('|' if maze.has_wall((maze.width - 1, y), Heading.E) else ' '))
    south = ('---' if maze.has_wall((x, 0), Heading.S) else '   ' for x in range(maze.width))
    lines.append('o' + 'o'.join(south) + 'o')
    return '\n'.join(lines) + '\n'


def _result(maze_name, algorithm_name):
    """Solve and return the maze, the mission, the path to show and its length in words."""
    maze = load_maze(maze_name)
    mission = solve(maze, load_algorithm(algorithm_name))
    if mission.phase != Phase.FINISHED:
        reason = 'no route' if mission.phase == Phase.NO_ROUTE else 'did not finish'
        return maze, mission, [], reason
    # Without a speed run the path is the way the search went.
    path = mission.speed_path or mission.search_path
    return maze, mission, path, str(len(path) - 1)


def _print_table():
    row = '{:8} {:14} {:>12} {:>13}  {}'
    print(row.format('maze', 'algorithm', 'search moves', 'cells visited', 'path length'))
    for maze_name in maze_names():
        for algorithm_name in algorithm_names():
            _, mission, _, length = _result(maze_name, algorithm_name)
            print(row.format(maze_name, algorithm_name, len(mission.search_path) - 1,
                             len(mission.visited), length))


def main(argv=None):
    parser = argparse.ArgumentParser(prog='solve', description=__doc__)
    parser.add_argument('--maze', choices=maze_names())
    parser.add_argument('--algorithm', choices=algorithm_names())
    parser.add_argument('--all', action='store_true', help='every algorithm on every maze')
    args = parser.parse_args(argv)
    if args.all:
        _print_table()
        return 0
    if not (args.maze and args.algorithm):
        parser.error('give --maze and --algorithm, or --all')
    maze, mission, path, length = _result(args.maze, args.algorithm)
    print(draw(maze, path), end='')
    print(f'search moves: {len(mission.search_path) - 1}')
    print(f'cells visited: {len(mission.visited)}')
    print(f'path length: {length}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
