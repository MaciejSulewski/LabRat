from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Heading, neighbour


def sides(known):
    return [((x, y), side) for x in range(known.width) for y in range(known.height)
            for side in Heading]


def test_only_the_outer_walls_are_known_at_first():
    known = KnownMaze(3, 2)
    for cell, side in sides(known):
        x, y = neighbour(cell, side)
        outer = not (0 <= x < 3 and 0 <= y < 2)
        assert known.get(cell, side) == (Wall.WALL if outer else Wall.UNKNOWN)


def test_set_updates_both_sides():
    known = KnownMaze(3, 3)
    assert known.set((1, 1), Heading.N, Wall.WALL) is False
    assert known.get((1, 2), Heading.S) == Wall.WALL


def test_newer_reading_wins_and_is_reported():
    known = KnownMaze(3, 3)
    known.set((1, 1), Heading.E, Wall.WALL)
    assert known.set((1, 1), Heading.E, Wall.WALL) is False
    assert known.set((2, 1), Heading.W, Wall.OPEN) is True
    assert known.get((1, 1), Heading.E) == Wall.OPEN


def test_an_unknown_reading_changes_nothing():
    known = KnownMaze(3, 3)
    known.set((1, 1), Heading.E, Wall.OPEN)
    assert known.set((1, 1), Heading.E, Wall.UNKNOWN) is False
    assert known.get((1, 1), Heading.E) == Wall.OPEN


def test_an_outer_wall_stays_whatever_is_read():
    known = KnownMaze(3, 3)
    assert known.set((0, 0), Heading.W, Wall.OPEN) is True
    assert known.get((0, 0), Heading.W) == Wall.WALL


def test_known_only_closes_unknown_walls_in_a_copy():
    known = KnownMaze(3, 3)
    known.set((0, 0), Heading.N, Wall.OPEN)
    closed = known.known_only()
    assert closed.get((0, 0), Heading.N) == Wall.OPEN
    assert closed.get((0, 0), Heading.E) == closed.get((1, 0), Heading.W) == Wall.WALL
    assert all(closed.get(cell, side) != Wall.UNKNOWN for cell, side in sides(closed))
    assert known.get((0, 0), Heading.E) == Wall.UNKNOWN
