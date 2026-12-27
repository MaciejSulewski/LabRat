from micromouse_bringup import options
from micromouse_bringup.options import (check_options, motion_parameters,
                                        navigator_parameters, referee_parameters, rviz_view)
from micromouse_core.maze import Heading, load_maze, parse_maze
import pytest


def test_known_names_pass():
    check_options('tiny', 'classic', 'flood_fill')


@pytest.mark.parametrize('names, known', [
    (('nope', 'classic', 'flood_fill'), ['island', 'simple', 'tiny']),
    (('tiny', 'nope', 'flood_fill'), ['classic', 'half']),
    (('tiny', 'classic', 'nope'), ['flood_fill', 'wall_follower']),
])
def test_unknown_name_lists_the_valid_ones(names, known):
    with pytest.raises(ValueError, match='nope') as error:
        check_options(*names)
    assert ', '.join(known) in str(error.value)


def test_motion_gets_the_start_and_the_robot_file():
    parameters = motion_parameters('tiny', 'classic')
    assert parameters['use_sim_time'] is True
    assert (parameters['start_x'], parameters['start_y']) == (0, 0)
    assert parameters['start_heading'] == Heading.N
    assert parameters['cell_size'] == 0.18
    assert parameters['stuck_time'] == 3.0


def test_navigator_gets_the_size_the_start_and_the_goals():
    assert navigator_parameters('tiny', 'classic', 'flood_fill') == {
        'use_sim_time': True, 'width': 4, 'height': 4, 'start_x': 0, 'start_y': 0,
        'start_heading': Heading.N, 'goal_x': [2], 'goal_y': [2], 'algorithm': 'flood_fill',
        'cell_size': 0.18, 'time_limit': 600.0}


def test_referee_gets_the_names_the_start_and_the_goals():
    assert referee_parameters('tiny', 'classic', 'flood_fill') == {
        'use_sim_time': True, 'maze': 'tiny', 'robot': 'classic', 'algorithm': 'flood_fill',
        'start_x': 0, 'start_y': 0, 'goal_x': [2], 'goal_y': [2], 'cell_size': 0.18}


@pytest.mark.parametrize('parameters', [navigator_parameters, referee_parameters])
def test_every_goal_cell_is_passed_on(parameters):
    values = parameters('simple', 'classic', 'flood_fill')
    goals = set(zip(values['goal_x'], values['goal_y']))
    assert goals == load_maze('simple').goals
    assert len(goals) == 4


@pytest.mark.parametrize('maze', ['island', 'simple', 'tiny'])
def test_what_drives_learns_no_maze_name_or_file(maze):
    for values in (motion_parameters(maze, 'classic'),
                   navigator_parameters(maze, 'classic', 'flood_fill')):
        for value in values.values():
            assert maze not in str(value) and '.txt' not in str(value)


def test_rows_columns_and_goals_are_not_mixed_up(monkeypatch):
    # The shipped mazes are square, so this one is wider than high.
    maze = parse_maze('o---o---o---o\n'
                      '|         G |\n'
                      'o   o---o   o\n'
                      '| S |     G |\n'
                      'o---o---o---o\n')
    monkeypatch.setattr(options, 'load_maze', lambda name: maze)
    navigator = navigator_parameters('wide', 'classic', 'flood_fill')
    assert (navigator['width'], navigator['height']) == (3, 2)
    for values in (navigator, referee_parameters('wide', 'classic', 'flood_fill')):
        assert (values['goal_x'], values['goal_y']) == ([2, 2], [0, 1])


@pytest.mark.parametrize('maze, robot, middle, scale', [
    ('simple', 'classic', 0.72, 500),
    ('simple', 'half', 0.36, 1000),
    ('tiny', 'classic', 0.36, 1000),
])
def test_rviz_view_frames_the_maze(maze, robot, middle, scale):
    assert rviz_view(maze, robot) == pytest.approx({'X': middle, 'Y': middle, 'Scale': scale})


def test_rviz_view_of_a_maze_that_is_not_square(monkeypatch):
    # 3 cells of 0.18 m wide and 2 high: the wider side sets the scale.
    maze = parse_maze('o---o---o---o\n'
                      '|         G |\n'
                      'o   o---o   o\n'
                      '| S |       |\n'
                      'o---o---o---o\n')
    monkeypatch.setattr(options, 'load_maze', lambda name: maze)
    assert rviz_view('wide', 'classic') == pytest.approx(
        {'X': 0.27, 'Y': 0.18, 'Scale': 720 / 0.54})
