"""
What a scan says about the walls and the place of the mouse, and how fast to drive.

A scan here is 5 ranges from right to left: index 0 is -90 degrees, 2 ahead, 4 is +90.
"""
import math

from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading

RIGHT, AHEAD, LEFT = 0, 2, 4


def _side_distance(cell_size, wall_thickness):
    """Return the range to a side wall from the middle of a cell."""
    return (cell_size - wall_thickness) / 2


def _is_wall(distance, centred, cell_size):
    """Tell if a range is a wall of this cell; centred is what it reads from the middle."""
    return distance < centred + cell_size / 2


def walls_from_scan(ranges, heading: Heading, cell_size, wall_thickness,
                    lidar_x) -> dict[Heading, Wall]:
    """Return all four walls of the cell, as seen by a mouse facing heading."""
    side = _side_distance(cell_size, wall_thickness)
    beams = {heading.right(): (ranges[RIGHT], side),
             heading: (ranges[AHEAD], side - lidar_x),
             heading.left(): (ranges[LEFT], side)}
    walls = {direction: Wall.WALL if _is_wall(distance, centred, cell_size) else Wall.OPEN
             for direction, (distance, centred) in beams.items()}
    walls[heading.opposite()] = Wall.UNKNOWN
    return walls


def side_offset(ranges, cell_size, wall_thickness) -> float | None:
    """Return how far left of the centre line the sensor is, None without a side wall."""
    side = _side_distance(cell_size, wall_thickness)
    offsets = [sign * (ranges[index] - side) for index, sign in ((RIGHT, 1), (LEFT, -1))
               if math.isfinite(ranges[index]) and _is_wall(ranges[index], side, cell_size)]
    return sum(offsets) / len(offsets) if offsets else None


def front_error(ranges, cell_size, wall_thickness, lidar_x) -> float | None:
    """Return the metres still to drive to the middle of a cell with a wall ahead, or None."""
    centred = _side_distance(cell_size, wall_thickness) - lidar_x
    ahead = ranges[AHEAD]
    if not (math.isfinite(ahead) and _is_wall(ahead, centred, cell_size)):
        return None
    return ahead - centred


def speed_at(distance_done, distance_total, top_speed, acceleration) -> float:
    """Return the speed of a move that starts and ends at rest."""
    from_an_end = max(0.0, min(distance_done, distance_total - distance_done))
    return min(top_speed, math.sqrt(2 * acceleration * from_an_end))
