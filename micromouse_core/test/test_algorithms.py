from micromouse_core import algorithms
from micromouse_core.algorithms import algorithm_names, flood_fill, load_algorithm, wall_follower
from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Heading
import pytest


def known_with(walls):
    known = KnownMaze(3, 3)
    for cell, side in walls:
        known.set(cell, side, Wall.WALL)
    return known


def test_flood_fill_distances_on_a_hand_made_maze():
    # o---o---o---o
    # |       | G |
    # o   o   o   o
    # |       |   |
    # o   o   o   o
    # |           |
    # o---o---o---o
    known = known_with([((1, 2), Heading.E), ((1, 1), Heading.E)])
    assert flood_fill.cell_values(known, {(2, 2)}) == {
        (0, 2): 6, (1, 2): 5, (2, 2): 0,
        (0, 1): 5, (1, 1): 4, (2, 1): 1,
        (0, 0): 4, (1, 0): 3, (2, 0): 2,
    }


@pytest.mark.parametrize('heading, expected', [
    (Heading.N, Heading.N),  # straight
    (Heading.E, Heading.E),  # straight
    (Heading.S, Heading.E),  # left
    (Heading.W, Heading.N),  # right
])
def test_flood_fill_prefers_straight_then_left_then_right(heading, expected):
    assert flood_fill.next_heading(KnownMaze(3, 3), (1, 1), heading, {(2, 2)}) == expected


def test_flood_fill_finds_no_way_out_of_a_walled_in_cell():
    known = known_with([((0, 0), Heading.N), ((0, 0), Heading.E)])
    assert flood_fill.next_heading(known, (0, 0), Heading.N, {(2, 2)}) is None
    assert (0, 0) not in flood_fill.cell_values(known, {(2, 2)})


@pytest.mark.parametrize('walls, expected', [
    ([], Heading.W),
    ([Heading.W], Heading.N),
    ([Heading.W, Heading.N], Heading.E),
    ([Heading.W, Heading.N, Heading.E], Heading.S),
    (list(Heading), None),
])
def test_wall_follower_tries_left_straight_right_back(walls, expected):
    known = known_with([((1, 1), side) for side in walls])
    assert wall_follower.next_heading(known, (1, 1), Heading.N, {(2, 2)}) == expected


def test_algorithms_are_loaded_by_file_name():
    assert algorithm_names() == ['flood_fill', 'wall_follower']
    assert load_algorithm('flood_fill') is flood_fill


def test_unknown_algorithm_lists_the_valid_ones():
    with pytest.raises(ValueError) as error:
        load_algorithm('nope')
    assert 'flood_fill' in str(error.value) and 'wall_follower' in str(error.value)


def test_a_new_file_is_found_without_editing_a_list(tmp_path, monkeypatch):
    (tmp_path / 'dropped_in.py').write_text('def next_heading(*args):\n    return None\n')
    monkeypatch.setattr(algorithms, '__path__', [*algorithms.__path__, str(tmp_path)])
    assert 'dropped_in' in algorithm_names()
    assert load_algorithm('dropped_in').next_heading() is None
