from micromouse_bringup.options import check_options, motion_parameters
from micromouse_core.maze import Heading
import pytest


def test_known_names_pass():
    check_options('tiny', 'classic', 'flood_fill')


@pytest.mark.parametrize('names, known', [
    (('nope', 'classic', 'flood_fill'), ['island', 'simple', 'tiny']),
    (('tiny', 'nope', 'flood_fill'), ['classic']),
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
