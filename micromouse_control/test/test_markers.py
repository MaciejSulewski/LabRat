from micromouse_control.markers import maze_markers
from micromouse_core.known_maze import KnownMaze, Wall
from micromouse_core.maze import Heading
from micromouse_msgs.msg import KnownMaze as KnownMazeMessage
import pytest
from visualization_msgs.msg import Marker

CELL = 0.18


def message(path=((0, 0), (1, 0))):
    """Return a 3x2 maze with its outer walls and one wall between (0, 0) and (1, 0)."""
    known = KnownMaze(3, 2)
    known.set((0, 0), Heading.E, Wall.WALL)
    known.set((1, 1), Heading.E, Wall.OPEN)
    values = [-1] * 6
    values[5] = 7  # cell (2, 1): rows of 3 cells, from (0, 0)
    values[1] = 0
    result = KnownMazeMessage(
        width=3, height=2, values=values, phase='SEARCH',
        walls=[int(known.get((x, y), side))
               for y in range(2) for x in range(3) for side in Heading],
        path_x=[x for x, _ in path], path_y=[y for _, y in path])
    result.header.stamp.sec = 12
    return result


def named(markers, namespace):
    return [marker for marker in markers.markers if marker.ns == namespace]


def places(marker):
    return [(point.x / CELL, point.y / CELL) for point in marker.points]


def segments(marker):
    points = [(round(x, 6), round(y, 6)) for x, y in places(marker)]
    return [tuple(sorted(points[i:i + 2])) for i in range(0, len(points), 2)]


@pytest.fixture
def markers():
    return maze_markers(message(), CELL)


def test_old_markers_are_deleted_first_and_all_are_in_the_map(markers):
    assert markers.markers[0].action == Marker.DELETEALL
    assert [marker.ns for marker in markers.markers] == [
        '', 'grid', 'walls', 'path', 'values', 'values']
    assert all(marker.header.frame_id == 'map' and marker.header.stamp.sec == 12
               for marker in markers.markers)
    assert len({(marker.ns, marker.id) for marker in markers.markers}) == 6


def test_line_widths_and_text_height_follow_the_cell(markers):
    widths = {marker.ns: marker.scale.x for marker in markers.markers[1:4]}
    assert widths == pytest.approx({'grid': 0.01 * CELL, 'walls': 0.07 * CELL,
                                    'path': 0.05 * CELL})
    assert [text.scale.z for text in named(markers, 'values')] == pytest.approx([0.3 * CELL] * 2)


def test_every_marker_is_opaque(markers):
    # The first one only deletes.
    assert [marker.color.a for marker in markers.markers[1:]] == [1.0] * 5


def test_grid_has_every_cell_border(markers):
    grid = named(markers, 'grid')[0]
    assert grid.type == Marker.LINE_LIST
    assert len(segments(grid)) == 4 + 3
    assert ((3.0, 0.0), (3.0, 2.0)) in segments(grid)
    assert ((0.0, 2.0), (3.0, 2.0)) in segments(grid)


def test_each_known_wall_is_drawn_once(markers):
    walls = named(markers, 'walls')[0]
    assert walls.type == Marker.LINE_LIST
    assert len(walls.points) == 2 * 11
    assert len(set(segments(walls))) == 11
    assert ((1.0, 0.0), (1.0, 1.0)) in segments(walls)


def test_values_are_in_the_middle_of_their_cells(markers):
    texts = {marker.text: marker for marker in named(markers, 'values')}
    assert sorted(texts) == ['0', '7']
    assert texts['7'].type == Marker.TEXT_VIEW_FACING
    place = texts['7'].pose.position
    assert (place.x, place.y) == pytest.approx((2.5 * CELL, 1.5 * CELL))


def test_path_goes_through_the_cell_centres(markers):
    path = named(markers, 'path')[0]
    assert path.type == Marker.LINE_STRIP
    assert places(path) == [pytest.approx((0.5, 0.5)), pytest.approx((1.5, 0.5))]


def test_a_path_of_one_cell_is_not_drawn():
    assert not named(maze_markers(message([(0, 0)]), CELL), 'path')
