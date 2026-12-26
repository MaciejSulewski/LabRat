"""Drive downhill on the distances to the target, through the walls known so far."""
from collections import deque

from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Cell, Heading, neighbour


def cell_values(known: KnownMaze, targets: set[Cell]) -> dict[Cell, int]:
    """Return the number of cells to drive from each cell to the nearest target."""
    # The targets are 0. Their open neighbours are 1, the neighbours of those are 2, and so
    # on: the queue hands out cells nearest first, so the first number a cell gets is the
    # smallest. An unknown wall counts as open. A cell that gets no number is cut off.
    values = dict.fromkeys(targets, 0)
    queue = deque(targets)
    while queue:
        cell = queue.popleft()
        for side in Heading:
            beyond = neighbour(cell, side)
            if known.get(cell, side) != Wall.WALL and beyond not in values:
                values[beyond] = values[cell] + 1
                queue.append(beyond)
    return values


def next_heading(known: KnownMaze, cell: Cell, heading: Heading,
                 targets: set[Cell]) -> Heading | None:
    values = cell_values(known, targets)
    # min keeps the first of equals, so this order is the preference on a tie.
    preference = (heading, heading.left(), heading.right(), heading.opposite())
    ways = [side for side in preference
            if known.get(cell, side) != Wall.WALL and neighbour(cell, side) in values]
    return min(ways, key=lambda side: values[neighbour(cell, side)], default=None)
