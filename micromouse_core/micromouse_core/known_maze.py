"""What the mouse knows about the walls so far."""
from enum import IntEnum

from micromouse_core.maze import Cell, Heading, neighbour


class Wall(IntEnum):
    UNKNOWN = 0
    OPEN = 1
    WALL = 2


class KnownMaze:

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        # Every wall is stored as seen from both of its cells; a missing side is unknown.
        self._sides = {(cell, heading): Wall.WALL
                       for cell in self._cells() for heading in Heading
                       if self._outer(cell, heading)}

    def get(self, cell: Cell, heading: Heading) -> Wall:
        return self._sides.get((cell, heading), Wall.UNKNOWN)

    def set(self, cell: Cell, heading: Heading, wall: Wall) -> bool:  # noqa: A003
        """Store a reading and return True if it contradicts an earlier one."""
        old = self.get(cell, heading)
        if wall == Wall.UNKNOWN:
            return False
        contradiction = old not in (Wall.UNKNOWN, wall)
        # The outer wall is a fact: a wrong reading must not lead the mouse out of the maze.
        if not self._outer(cell, heading):
            self._sides[cell, heading] = wall
            self._sides[neighbour(cell, heading), heading.opposite()] = wall
        return contradiction

    def known_only(self) -> 'KnownMaze':
        """Return a copy in which every unknown wall is a wall."""
        closed = KnownMaze(self.width, self.height)
        closed._sides = {(cell, heading): self._sides.get((cell, heading), Wall.WALL)
                         for cell in self._cells() for heading in Heading}
        return closed

    def _cells(self):
        return [(x, y) for x in range(self.width) for y in range(self.height)]

    def _outer(self, cell, heading):
        x, y = neighbour(cell, heading)
        return not (0 <= x < self.width and 0 <= y < self.height)
