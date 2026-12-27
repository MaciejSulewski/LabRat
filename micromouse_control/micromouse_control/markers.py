"""The maze the mouse knows, as RViz markers."""
from geometry_msgs.msg import Point
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading
from visualization_msgs.msg import Marker, MarkerArray

# The two ends of each side of cell (0, 0), in cells.
SIDE_ENDS = {Heading.N: ((0, 1), (1, 1)), Heading.E: ((1, 0), (1, 1)),
             Heading.S: ((0, 0), (1, 0)), Heading.W: ((0, 0), (0, 1))}

GREY = (0.5, 0.5, 0.5)
RED = (0.9, 0.1, 0.1)
GREEN = (0.1, 0.8, 0.2)
WHITE = (1.0, 1.0, 1.0)


def maze_markers(message, cell_size):
    """
    Return the markers for a KnownMaze message.

    The grid is a marker too: an RViz Grid has a fixed cell size and place.
    """
    width, height = message.width, message.height

    def marker(namespace, marker_type, size=0.0, colour=WHITE, number=0):
        """Make a marker; size is the line width or the text height, in cells."""
        result = Marker(ns=namespace, id=number, type=marker_type)
        result.header.frame_id = 'map'
        result.header.stamp = message.header.stamp
        result.scale.x = result.scale.z = size * cell_size
        result.color.r, result.color.g, result.color.b = colour
        result.color.a = 1.0
        return result

    def point(x, y):
        return Point(x=x * cell_size, y=y * cell_size)

    def centre(index):
        return point(index % width + 0.5, index // width + 0.5)

    grid = marker('grid', Marker.LINE_LIST, 0.01, GREY)
    for x in range(width + 1):
        grid.points += [point(x, 0), point(x, height)]
    for y in range(height + 1):
        grid.points += [point(0, y), point(width, y)]

    # Two cells share a wall; a dict keeps each once, in a fixed order.
    ends = {}
    for number, wall in enumerate(message.walls):
        if wall == Wall.WALL:
            index, side = divmod(number, len(Heading))
            x, y = index % width, index // width
            ends[tuple((x + dx, y + dy) for dx, dy in SIDE_ENDS[side])] = None
    walls = marker('walls', Marker.LINE_LIST, 0.07, RED)
    walls.points = [point(*end) for pair in ends for end in pair]

    markers = [Marker(action=Marker.DELETEALL), grid, walls]
    markers[0].header = grid.header
    if len(message.path_x) > 1:
        path = marker('path', Marker.LINE_STRIP, 0.05, GREEN)
        path.points = [point(x + 0.5, y + 0.5)
                       for x, y in zip(message.path_x, message.path_y)]
        markers.append(path)
    for index, value in enumerate(message.values):
        if value != -1:
            text = marker('values', Marker.TEXT_VIEW_FACING, 0.3, number=index)
            text.pose.position = centre(index)
            text.text = str(value)
            markers.append(text)
    return MarkerArray(markers=markers)
