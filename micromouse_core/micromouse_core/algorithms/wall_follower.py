"""Keep the left hand on the wall. It uses no map, so it cannot solve a maze with an island."""
from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Cell, Heading

# There is nothing to plan a speed run with, so the run ends at the goal.
KEEPS_MAP = False


def next_heading(known: KnownMaze, cell: Cell, heading: Heading,
                 targets: set[Cell]) -> Heading | None:
    for side in (heading.left(), heading, heading.right(), heading.opposite()):
        if known.get(cell, side) != Wall.WALL:
            return side
    return None
