"""
The run of the mouse: search for the goal, return to the start, then a fast run.

The caller drives: sense, next_move, carry the move out, arrived, and again from sense.
"""
from dataclasses import dataclass
from enum import auto, Enum
from itertools import takewhile
import operator

from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Cell, Heading, neighbour


class AlgorithmError(RuntimeError):
    pass


@dataclass(frozen=True)
class Move:
    heading: Heading
    cells: int
    fast: bool


class Phase(Enum):
    SEARCH = auto()
    RETURN = auto()
    SPEED_RUN = auto()
    FINISHED = auto()
    NO_ROUTE = auto()
    STUCK = auto()
    TIMEOUT = auto()


# The phases in which the run is not over yet.
RUNNING = (Phase.SEARCH, Phase.RETURN, Phase.SPEED_RUN)


class Mission:

    def __init__(self, algorithm, width: int, height: int, start: Cell,
                 start_heading: Heading, goals: set[Cell]):
        self.known = KnownMaze(width, height)
        self.phase = Phase.SEARCH
        self.cell = start
        self.heading = start_heading
        self.visited = {start}
        self.search_path = [start]
        self.speed_path = []
        self._algorithm = algorithm
        self._start = start
        self._goals = frozenset(goals)
        self._speed_move = None
        # The phase the run ended in, once it is over.
        self._ended_in = None

    def sense(self, walls: dict[Heading, Wall]) -> list[Heading]:
        """Store the walls of the current cell and return the sides that contradict."""
        return [side for side, wall in walls.items() if self.known.set(self.cell, side, wall)]

    def next_move(self) -> Move | None:
        """Return the move to make now, or None when the run is over."""
        if self.phase == Phase.SPEED_RUN:
            self._speed_move = self._plan_straight()
            return self._speed_move
        if self.phase not in RUNNING:
            return None
        heading = self._ask(self.known, self.cell, self.heading, self._targets())
        if heading is None:
            self.stop(Phase.NO_ROUTE)
            return None
        return Move(heading, 1, False)

    def cell_values(self) -> dict[Cell, int]:
        """Return the numbers the algorithm uses now, to show them; {} if it has none."""
        cell_values = getattr(self._algorithm, 'cell_values', None)
        if cell_values is None:
            return {}
        # speed_path starts with the speed run, so a run that ended in it keeps its numbers.
        known = self.known.known_only() if self.speed_path else self.known
        try:
            values = cell_values(known, set(self._targets()))
            # index refuses what is not a whole number; the message could not carry it.
            numbers = {cell: operator.index(number) for cell, number in values.items()}
            if any(not -2**31 <= number < 2**31 for number in numbers.values()):
                raise OverflowError('a number does not fit in int32')
            return numbers
        except Exception as error:
            raise self._error(f'failed: {error!r}') from error

    def arrived(self, cell: Cell, heading: Heading):
        for side in Heading:
            if neighbour(self.cell, side) == cell:
                # The mouse drove through it, whatever was or was not read before.
                self.known.set(self.cell, side, Wall.OPEN)
        driven = self._driven(cell)
        self.cell = cell
        self.heading = heading
        self.visited.update(driven)
        if self.phase == Phase.SEARCH:
            self.search_path.append(cell)
            if cell in self._goals:
                keeps_map = getattr(self._algorithm, 'KEEPS_MAP', True)
                self.stop(Phase.RETURN if keeps_map else Phase.FINISHED)
        elif self.phase == Phase.RETURN:
            if cell == self._start:
                self.speed_path = [cell]
                self.stop(Phase.SPEED_RUN)
        elif self.phase == Phase.SPEED_RUN:
            self.speed_path.extend(driven)
            if cell in self._goals:
                self.stop(Phase.FINISHED)

    def stop(self, phase: Phase):
        """Change the phase, unless the run is already over."""
        if self.phase in RUNNING:
            if phase not in RUNNING:
                self._ended_in = self.phase
            self.phase = phase

    def _targets(self):
        phase = self._ended_in or self.phase
        return {self._start} if phase == Phase.RETURN else self._goals

    def _driven(self, cell):
        """Return the cells passed to get to cell: the whole planned straight, or cell alone."""
        move, self._speed_move = self._speed_move, None
        if cell == self.cell:
            return []
        if move:
            way = [self.cell]
            for _ in range(move.cells):
                way.append(neighbour(way[-1], move.heading))
            if way[-1] == cell:
                return way[1:]
        return [cell]

    def _plan_straight(self):
        """Plan to a goal on the known walls only and return the first straight as one move."""
        known = self.known.known_only()
        cell, heading, headings = self.cell, self.heading, []
        while cell not in self._goals:
            if len(headings) == known.width * known.height:
                self.stop(Phase.TIMEOUT)
                return None
            heading = self._ask(known, cell, heading, self._goals)
            if heading is None:
                self.stop(Phase.NO_ROUTE)
                return None
            cell = neighbour(cell, heading)
            headings.append(heading)
        straight = list(takewhile(lambda next_one: next_one == headings[0], headings))
        return Move(headings[0], len(straight), True)

    def _ask(self, known, cell, heading, targets):
        """Ask the algorithm for a heading and check the answer."""
        try:
            # A copy of the targets, so that an algorithm cannot change the goals.
            answer = self._algorithm.next_heading(known, cell, heading, set(targets))
        except Exception as error:
            raise self._error(f'failed: {error!r}') from error
        if answer is None:
            return None
        if not isinstance(answer, Heading):
            raise self._error(f'returned {answer!r}, which is not a Heading')
        if known.get(cell, answer) == Wall.WALL:
            raise self._error(f'returned {answer.name} into a known wall at {cell}')
        return answer

    def _error(self, reason):
        name = self._algorithm.__name__.rpartition('.')[2]
        return AlgorithmError(f'algorithm "{name}" {reason}')
