import math

from micromouse_core.maze import (Heading, load_maze, maze_names, MazeError, neighbour,
                                  parse_maze, yaw_of)
import pytest

SMALL = 'o---o---o\n| G     |\no---o   o\n| S     |\no---o---o\n'


def small(line, text):
    """Return SMALL with one line (counted from 1) replaced."""
    lines = SMALL.splitlines()
    lines[line - 1] = text
    return '\n'.join(lines) + '\n'


def test_headings_turn_and_move():
    assert Heading.N.left() == Heading.W
    assert Heading.W.right() == Heading.N
    assert Heading.E.opposite() == Heading.W
    assert [neighbour((1, 1), heading) for heading in Heading] == [(1, 2), (2, 1), (1, 0), (0, 1)]


def test_yaw_is_counter_clockwise_from_east():
    assert [yaw_of(heading) for heading in Heading] == [math.pi / 2, 0.0, -math.pi / 2, math.pi]


def test_reads_cells_and_walls():
    maze = parse_maze(SMALL)
    assert (maze.width, maze.height) == (2, 2)
    assert maze.start == (0, 0) and maze.start_heading == Heading.E
    assert maze.goals == {(0, 1)}
    assert maze.has_wall((0, 0), Heading.N) and maze.has_wall((0, 1), Heading.S)
    assert not maze.has_wall((1, 0), Heading.N)
    assert len(maze.walls()) == 9


def test_crlf_and_trailing_blank_lines_load_the_same():
    assert parse_maze(SMALL.replace('\n', '\r\n') + '\n\n') == parse_maze(SMALL)


def test_maze_need_not_be_square():
    maze = parse_maze('o---o---o---o\n|         G |\no   o   o   o\n'
                      '| S |       |\no---o---o---o\n')
    assert (maze.width, maze.height) == (3, 2)


@pytest.mark.parametrize('text, line, reason', [
    (small(3, 'o---o   o '), 3, 'uneven row'),
    (SMALL + 'o---o---o\n', 6, 'uneven row'),
    (small(1, 'o---o   o'), 1, 'outer wall'),
    (small(5, 'o   o---o'), 5, 'outer wall'),
    (small(2, '  G     |'), 2, 'outer wall'),
    (small(4, '| S      '), 4, 'outer wall'),
    (small(2, '| X     |'), 2, 'bad character'),
    (small(2, '| G x   |'), 2, 'bad character'),
    (small(2, '|G      |'), 2, 'bad character'),
    (small(3, 'o-x-o   o'), 3, 'bad character'),
    (small(3, 'x---o   o'), 3, 'bad character'),
    (small(2, '| S     |'), 4, 'second S'),
    ('o---o---o---o\n| G         |\no   o   o   o\n|     S     |\no---o---o---o\n',
     4, 'corner'),
    (small(3, 'o   o   o'), 4, 'exit'),
])
def test_broken_maze_is_rejected_with_its_line(text, line, reason):
    with pytest.raises(MazeError, match=f'line {line}: .*{reason}'):
        parse_maze(text)


@pytest.mark.parametrize('text, reason', [
    ('', 'empty'),
    (small(4, '|       |'), 'no start'),
    (small(2, '|       |'), 'no goal'),
    (small(2, '| G | G |'), 'goal cells are not connected'),
    (small(2, '| G |   |').replace('o---o   o', 'o---o---o'), 'cannot be reached'),
])
def test_broken_maze_is_rejected(text, reason):
    with pytest.raises(MazeError, match=reason):
        parse_maze(text)


def test_unknown_maze_name_lists_the_known_ones():
    with pytest.raises(MazeError) as error:
        load_maze('nope')
    for name in ('tiny', 'simple', 'island'):
        assert name in str(error.value)


def test_shipped_mazes_load():
    assert maze_names() == ['island', 'simple', 'tiny']
    sizes = {name: (load_maze(name).width, load_maze(name).height) for name in maze_names()}
    assert sizes == {'tiny': (4, 4), 'simple': (8, 8), 'island': (8, 8)}
