import math

from micromouse_control.sensing import (edge_error, front_error, LEFT, near_border, RIGHT,
                                        side_beam_place, side_offset, side_walls, speed_at,
                                        walls_from_scan)
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading
import pytest

# Classic cell size and wall thickness: a centred mouse is 0.084 from the side walls.
SIZES = (0.18, 0.012)
INF = math.inf
CENTRED = [0.084, INF, 0.039, INF, 0.084]


def test_walls_all_round():
    assert walls_from_scan(CENTRED, Heading.N, *SIZES, 0.045) == {
        Heading.N: Wall.WALL, Heading.W: Wall.WALL, Heading.E: Wall.WALL,
        Heading.S: Wall.UNKNOWN}


def test_left_of_south_is_east():
    walls = walls_from_scan([0.264, INF, INF, INF, 0.084], Heading.S, *SIZES, 0.045)
    assert walls == {Heading.S: Wall.OPEN, Heading.E: Wall.WALL, Heading.W: Wall.OPEN,
                     Heading.N: Wall.UNKNOWN}


def test_too_close_to_measure_is_a_wall():
    walls = walls_from_scan([-INF, INF, INF, INF, INF], Heading.N, *SIZES, 0.045)
    assert walls[Heading.E] == Wall.WALL


def test_the_next_wall_ahead_is_not_of_this_cell():
    # The sensor is ahead of the axle, so the limit ahead (0.129) is shorter than to a side.
    walls = walls_from_scan([INF, INF, 0.15, INF, INF], Heading.N, *SIZES, 0.045)
    assert walls[Heading.N] == Wall.OPEN


def test_ten_millimetres_left():
    assert side_offset([0.094, INF, INF, INF, 0.074], *SIZES) == pytest.approx(0.010)


def test_two_side_walls_give_the_mean():
    assert side_offset([0.094, INF, INF, INF, 0.078], *SIZES) == pytest.approx(0.008)


@pytest.mark.parametrize('ranges', [
    [INF, INF, INF, INF, 0.074],
    [0.094, INF, INF, INF, INF],
    [0.094, INF, INF, INF, -INF],
    [-INF, INF, INF, INF, 0.074],
])
def test_one_side_wall_is_enough(ranges):
    assert side_offset(ranges, *SIZES) == pytest.approx(0.010)


def test_no_side_wall_no_offset():
    assert side_offset([INF, INF, 0.039, INF, 0.264], *SIZES) is None


def test_side_walls_right_only():
    assert side_walls([0.084, INF, INF, INF, 0.264], *SIZES) == {RIGHT: True, LEFT: False}


@pytest.mark.parametrize('index, place', [(RIGHT, 0.053162), (LEFT, 0.036389)])
def test_pointing_left_the_right_beam_meets_the_wall_further_ahead(index, place):
    # 0.1 rad: 0.045 * cos + and - 0.084 * sin
    assert side_beam_place(index, 0.1, *SIZES, 0.045) == pytest.approx(place, abs=1e-5)


@pytest.mark.parametrize('begins, edge', [(True, 0.074), (False, 0.106)])
@pytest.mark.parametrize('cells', [-3, 0, 2])
def test_edge_error_is_how_far_the_place_is_past_the_edge(begins, edge, cells):
    # The border is 0.09 from the middle of a cell, and a wall is seen 0.016 around it.
    place = edge + cells * 0.18 + 0.005
    assert edge_error(place, begins, 0.18, 0.016) == pytest.approx(0.005)


# The classic sizes: borders at 0.09 and every 0.18 from there, a reach of 16 mm.
@pytest.mark.parametrize('place, near', [
    (0.075, True), (0.09, True), (0.105, True), (0.255, True), (0.27, True), (0.285, True),
    (-0.09, True), (0.0, False), (0.073, False), (0.107, False),
])
def test_near_border(place, near):
    assert near_border(place, 0.18, 0.016) == near


def test_front_error():
    assert front_error([INF, INF, 0.059, INF, INF], *SIZES, 0.045) == pytest.approx(0.020)


@pytest.mark.parametrize('ahead', [0.219, INF, -INF, math.nan])
def test_no_front_wall_of_this_cell_no_error(ahead):
    assert front_error([INF, INF, ahead, INF, INF], *SIZES, 0.045) is None


def test_speed_starts_and_ends_at_zero():
    for done in (-0.1, 0.0, 1.0, 1.1):
        assert speed_at(done, 1.0, 0.3, 0.5) == 0.0


def test_speed_ramps_to_the_top_speed_and_stays_below_it():
    assert speed_at(0.5, 1.0, 0.3, 0.5) == 0.3
    # 10 mm from either end: sqrt(2 * 0.5 * 0.01)
    assert speed_at(0.01, 1.0, 0.3, 0.5) == pytest.approx(0.1)
    assert speed_at(0.99, 1.0, 0.3, 0.5) == pytest.approx(0.1)
    assert all(0.0 <= speed_at(step / 100, 1.0, 0.3, 0.5) <= 0.3 for step in range(101))
