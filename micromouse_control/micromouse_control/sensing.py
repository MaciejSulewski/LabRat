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


def side_walls(ranges, cell_size, wall_thickness) -> dict[int, bool]:
    """Tell for the right and the left beam if it meets a side wall of this corridor."""
    side = _side_distance(cell_size, wall_thickness)
    return {index: _is_wall(ranges[index], side, cell_size) for index in (RIGHT, LEFT)}


def side_beam_place(index, yaw_error, cell_size, wall_thickness, lidar_x) -> float:
    """
    Return how far ahead of the axle, along the corridor, a side beam meets the wall.

    yaw_error is positive when the mouse points left of the corridor.
    """
    # Pointed to the left, the right beam meets the wall further ahead, the left one further back.
    sign = 1 if index == RIGHT else -1
    side = _side_distance(cell_size, wall_thickness)
    return lidar_x * math.cos(yaw_error) + sign * side * math.sin(yaw_error)


def edge_error(place, begins, cell_size, reach) -> float:
    """
    Return how far place is past the nearest place where a side wall is first or last seen.

    place is measured along the corridor from the middle of any cell. A wall is first seen
    (begins) reach before a border between cells, and last seen reach behind one.
    """
    edge = cell_size / 2 + (-reach if begins else reach)
    return math.remainder(place - edge, cell_size)


def near_border(place, cell_size, reach) -> bool:
    """
    Tell if place is within reach of a border between cells.

    place is measured along the corridor from the middle of any cell.
    """
    return abs(math.remainder(place - cell_size / 2, cell_size)) <= reach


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
