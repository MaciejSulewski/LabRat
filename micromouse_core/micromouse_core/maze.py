"""
The maze model, the maze file parser and the maze files that come with the package.

Cells are (x, y), x to the east, y to the north, (0, 0) the south-west corner.
"""
from dataclasses import dataclass
from enum import IntEnum
import math
from pathlib import Path

from ament_index_python.packages import get_package_share_directory

Cell = tuple[int, int]


class Heading(IntEnum):
    N = 0
    E = 1
    S = 2
    W = 3

    def left(self):
        return Heading((self - 1) % 4)

    def right(self):
        return Heading((self + 1) % 4)

    def opposite(self):
        return Heading((self + 2) % 4)


STEPS = {Heading.N: (0, 1), Heading.E: (1, 0), Heading.S: (0, -1), Heading.W: (-1, 0)}


def neighbour(cell: Cell, heading: Heading) -> Cell:
    dx, dy = STEPS[heading]
    return (cell[0] + dx, cell[1] + dy)


def yaw_of(heading: Heading) -> float:
    """Return the yaw of a heading: 0 is east, counter-clockwise positive."""
    dx, dy = STEPS[heading]
    return math.atan2(dy, dx)


@dataclass(frozen=True)
class Maze:
    width: int
    height: int
    start: Cell
    start_heading: Heading
    goals: frozenset[Cell]
    # Every wall as seen from both of its cells, so that has_wall is one lookup.
    sides: frozenset[tuple[Cell, Heading]]

    def has_wall(self, cell: Cell, heading: Heading) -> bool:
        return (cell, heading) in self.sides

    def walls(self) -> list[tuple[Cell, Heading]]:
        """Return each physical wall once."""
        # An inner wall is the N or E side of a cell; the S and W borders have only one cell.
        return sorted(
            (cell, heading) for cell, heading in self.sides
            if self._inside(cell) and (
                heading in (Heading.N, Heading.E)
                or not self._inside(neighbour(cell, heading))))

    def _inside(self, cell):
        return 0 <= cell[0] < self.width and 0 <= cell[1] < self.height


class MazeError(ValueError):
    pass


def _error(line, reason):
    return MazeError(f'line {line}: {reason}')


def _add_wall(sides, cell, heading):
    sides.add((cell, heading))
    sides.add((neighbour(cell, heading), heading.opposite()))


def _read_edge_line(line, number, y, outer, sides):
    """Read the walls on the north side of row y; y is -1 for the south edge."""
    if set(line[::4]) != {'o'}:
        raise _error(number, 'bad character, expected "o" at every post')
    for x in range(len(line) // 4):
        wall = line[4 * x + 1:4 * x + 4]
        if wall not in ('---', '   '):
            raise _error(number, f'bad character, expected "---" or spaces, got "{wall}"')
        if wall == '---':
            _add_wall(sides, (x, y), Heading.N)
        elif outer:
            raise _error(number, 'hole in the outer wall')


def _read_cell_line(line, number, y, sides):
    """Read the walls between the cells of row y and return its (mark, cell) pairs."""
    width = len(line) // 4
    for x in range(width + 1):
        border = line[4 * x]
        if border not in '| ':
            raise _error(number, f'bad character "{border}", expected "|" or a space')
        if border == '|':
            _add_wall(sides, (x, y), Heading.W)
        elif x in (0, width):
            raise _error(number, 'hole in the outer wall')
    marks = []
    for x in range(width):
        middle = line[4 * x + 1:4 * x + 4]
        if middle not in ('   ', ' S ', ' G '):
            raise _error(number, f'bad character in "{middle}", expected "S", "G" or spaces')
        if middle != '   ':
            marks.append((middle[1], (x, y)))
    return marks


def _reachable(sides, first, allowed):
    """Return the allowed cells that can be driven to from first through allowed cells."""
    seen, queue = {first}, [first]
    while queue:
        cell = queue.pop()
        for heading in Heading:
            beyond = neighbour(cell, heading)
            if (cell, heading) not in sides and beyond in allowed and beyond not in seen:
                seen.add(beyond)
                queue.append(beyond)
    return seen


def parse_maze(text: str) -> Maze:
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise MazeError('the maze is empty')
    width, height = len(lines[0]) // 4, len(lines) // 2
    for number, line in enumerate(lines, 1):
        if width < 1 or len(line) != 4 * width + 1:
            raise _error(number, 'uneven row, every line needs 4 * width + 1 characters')
    if height < 1 or len(lines) != 2 * height + 1:
        raise _error(len(lines), 'uneven row count, expected 2 * height + 1 lines')

    sides, goals, start, start_line = set(), set(), None, 0
    for index, line in enumerate(lines):
        number, y = index + 1, height - 1 - index // 2
        if index % 2 == 0:
            _read_edge_line(line, number, y, index in (0, 2 * height), sides)
            continue
        for mark, cell in _read_cell_line(line, number, y, sides):
            if mark == 'G':
                goals.add(cell)
            elif start is None:
                start, start_line = cell, number
            else:
                raise _error(number, 'second S, a maze has one start')

    if start is None:
        raise MazeError('no start cell (S)')
    if not goals:
        raise MazeError('no goal cell (G)')
    if start[0] not in (0, width - 1) or start[1] not in (0, height - 1):
        raise _error(start_line, 'the start must be a corner cell')
    exits = [heading for heading in Heading if (start, heading) not in sides]
    if len(exits) != 1:
        raise _error(start_line, f'the start must have exactly one exit, it has {len(exits)}')
    if _reachable(sides, next(iter(goals)), goals) != goals:
        raise MazeError('the goal cells are not connected to each other')
    cells = {(x, y) for x in range(width) for y in range(height)}
    if not goals & _reachable(sides, start, cells):
        raise MazeError('the goal cannot be reached from the start')
    return Maze(width, height, start, exits[0], frozenset(goals), frozenset(sides))


def _maze_folder():
    return Path(get_package_share_directory('micromouse_core')) / 'mazes'


def maze_names() -> list[str]:
    return sorted(path.stem for path in _maze_folder().glob('*.txt'))


def load_maze(name: str) -> Maze:
    # Only a listed name is opened, so a name cannot point outside the maze folder.
    if name not in maze_names():
        raise MazeError(f'unknown maze "{name}", known mazes: {", ".join(maze_names())}')
    return parse_maze((_maze_folder() / f'{name}.txt').read_text(encoding='utf-8'))
