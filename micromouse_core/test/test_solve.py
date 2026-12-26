from micromouse_core.algorithms import algorithm_names
from micromouse_core.maze import load_maze, maze_names, parse_maze
from micromouse_core.solve import draw, main
import pytest


@pytest.mark.parametrize('name', maze_names())
def test_drawing_without_a_path_reads_back_as_the_same_maze(name):
    maze = load_maze(name)
    assert parse_maze(draw(maze, [])) == maze


def test_one_run_prints_the_maze_with_the_path_and_the_numbers(capsys):
    assert main(['--maze', 'tiny', '--algorithm', 'flood_fill']) == 0
    out = capsys.readouterr().out
    assert out.startswith('o---o---o---o---o\n')
    assert '| S ' in out and ' G ' in out and ' * ' in out
    for label in ('search moves: ', 'cells visited: ', 'path length: '):
        assert label in out


def test_a_run_that_does_not_finish_says_so(capsys):
    assert main(['--maze', 'island', '--algorithm', 'wall_follower']) == 0
    out = capsys.readouterr().out
    assert 'did not finish' in out and '*' not in out
    assert 'search moves: 256\n' in out


def test_all_prints_one_row_per_maze_and_algorithm(capsys):
    assert main(['--all']) == 0
    rows = capsys.readouterr().out.splitlines()[1:]
    assert [row.split()[:2] for row in rows] == [
        [maze, algorithm] for maze in maze_names() for algorithm in algorithm_names()]
    failed = [row.split()[:2] for row in rows if 'did not finish' in row]
    assert failed == [['island', 'wall_follower']]


@pytest.mark.parametrize('argv, valid', [
    (['--maze', 'nope', '--algorithm', 'flood_fill'], maze_names),
    (['--maze', 'tiny', '--algorithm', 'nope'], algorithm_names),
])
def test_unknown_names_exit_2_and_list_the_valid_ones(argv, valid, capsys):
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code == 2
    message = capsys.readouterr().err
    assert all(name in message for name in valid())


def test_maze_and_algorithm_are_needed_without_all(capsys):
    with pytest.raises(SystemExit) as error:
        main(['--maze', 'tiny'])
    assert error.value.code == 2
