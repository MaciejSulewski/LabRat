import math

from micromouse_control.sensing import front_error, side_offset, speed_at, walls_from_scan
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
