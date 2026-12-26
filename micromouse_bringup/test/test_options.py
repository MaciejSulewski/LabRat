from micromouse_bringup.options import check_options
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
