"""
The run of the mouse: search for the goal, return to the start, then a fast run.

The caller drives: sense, next_move, carry the move out, arrived, and again from sense.
"""
from dataclasses import dataclass
from enum import auto, Enum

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
        self._speed_moves = []

    def sense(self, walls: dict[Heading, Wall]) -> list[Heading]:
        """Store the walls of the current cell and return the sides that contradict."""
        return [side for side, wall in walls.items() if self.known.set(self.cell, side, wall)]

    def next_move(self) -> Move | None:
        """Return the move to make now, or None when the run is over."""
        if self.phase == Phase.SPEED_RUN and not self.speed_path:
            self._plan_speed_run()
        if self.phase == Phase.SPEED_RUN:
            return self._speed_moves[0]
        if self.phase not in (Phase.SEARCH, Phase.RETURN):
            return None
        targets = self._goals if self.phase == Phase.SEARCH else {self._start}
        heading = self._ask(self.known, self.cell, self.heading, targets)
        if heading is None:
            self.stop(Phase.NO_ROUTE)
            return None
        return Move(heading, 1, False)

    def arrived(self, cell: Cell, heading: Heading):
        self.cell = cell
        self.heading = heading
        self.visited.add(cell)
        if self.phase == Phase.SEARCH:
            self.search_path.append(cell)
            if cell in self._goals:
                keeps_map = getattr(self._algorithm, 'KEEPS_MAP', True)
                self.stop(Phase.RETURN if keeps_map else Phase.FINISHED)
        elif self.phase == Phase.RETURN:
            if cell == self._start:
                self.stop(Phase.SPEED_RUN)
        elif self.phase == Phase.SPEED_RUN:
            self._speed_moves.pop(0)
            if cell in self._goals:
                self.stop(Phase.FINISHED)
            elif not self._speed_moves:
                self.stop(Phase.STUCK)

    def stop(self, phase: Phase):
        self.phase = phase

    def _plan_speed_run(self):
        """Ask the algorithm cell by cell, on the known walls only, and join straights."""
        known = self.known.known_only()
        cell, heading, path, moves = self.cell, self.heading, [self.cell], []
        limit = known.width * known.height
        while cell not in self._goals:
            if len(path) > limit:
                raise self._error(f'found no goal in {limit} steps of the speed run')
            heading = self._ask(known, cell, heading, self._goals)
            if heading is None:
                self.stop(Phase.NO_ROUTE)
                return
            cell = neighbour(cell, heading)
            path.append(cell)
            if moves and moves[-1].heading == heading:
                moves[-1] = Move(heading, moves[-1].cells + 1, True)
            else:
                moves.append(Move(heading, 1, True))
        self.speed_path, self._speed_moves = path, moves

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
