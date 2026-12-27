import math

from micromouse_control.pose import angle_between, Pose
from micromouse_control.sensing import side_offset
from micromouse_core.maze import Heading, STEPS, yaw_of
import pytest

LIDAR_X = 0.045
# The side limit of classic.
SIDE_LIMIT = 0.005
SIZES = (0.18, 0.012)


def test_advance_facing_north_changes_only_y():
    pose = Pose(0.09, 0.09, math.pi / 2)
    pose.advance(0.1)
    assert (pose.x, pose.y) == pytest.approx((0.09, 0.19))


def test_to_go_right_of_the_line_is_negative_left():
    pose = Pose(0.095, 0.09, math.pi / 2)
    assert pose.to_go((0.09, 0.27), Heading.N) == pytest.approx((0.18, -0.005))


@pytest.mark.parametrize('heading', Heading)
def test_move_along_changes_only_the_distance_to_go(heading):
    pose = Pose(0.0, 0.0, yaw_of(heading))
    pose.move_along(heading, 0.01)
    assert pose.to_go((0.0, 0.0), heading) == pytest.approx((-0.01, 0.0))


def test_angle_between_takes_the_short_way():
    assert angle_between(math.pi, -math.pi + 0.1) == pytest.approx(-0.1)


def side_ranges(x, y, yaw, heading):
    """Return the scan of a corridor along heading with its centre line through (0, 0)."""
    dx, dy = STEPS[heading]
    error = angle_between(yaw, yaw_of(heading))
    # How far the sensor, not the axle, is left of the centre line.
    left = x * -dy + y * dx + LIDAR_X * math.sin(error)
    half = (SIZES[0] - SIZES[1]) / 2
    return [(half + left) / math.cos(error), math.inf, math.inf, math.inf,
            (half - left) / math.cos(error)]


@pytest.mark.parametrize('heading', Heading)
@pytest.mark.parametrize('left, turn', [
    (0.01, 0.03), (0.01, -0.03), (-0.01, 0.03), (-0.01, -0.03)])
def test_scans_correct_a_wrong_pose(heading, left, turn):
    dx, dy = STEPS[heading]
    true = Pose(0.0, 0.0, yaw_of(heading))
    pose = Pose(left * -dy, left * dx, yaw_of(heading) + turn)
    target = (0.36 * dx, 0.36 * dy)
    for _ in range(72):
        true.advance(0.005)
        pose.advance(0.005)
        offset = side_offset(side_ranges(true.x, true.y, true.yaw, heading), *SIZES)
        pose.correct_side(target, heading, offset, LIDAR_X, SIDE_LIMIT)
    assert abs(pose.to_go(target, heading)[1]) < 0.002
    assert abs(angle_between(pose.yaw, true.yaw)) < 0.01


@pytest.mark.parametrize('heading', Heading)
def test_front_wall_removes_the_distance_error(heading):
    pose = Pose(0.0, 0.0, yaw_of(heading))
    dx, dy = STEPS[heading]
    target = (0.05 * dx, 0.05 * dy)
    for _ in range(20):
        # The mouse really is 10 mm further from the target than it thinks.
        pose.correct_front(target, heading, 0.06)
    assert pose.to_go(target, heading)[0] == pytest.approx(0.06, abs=0.0002)


@pytest.mark.parametrize('heading', Heading)
def test_offset_that_the_turn_explains_changes_nothing(heading):
    # Turned 0.1 rad to the left, the sensor ahead of the axle is left of the line.
    pose = Pose(0.0, 0.0, yaw_of(heading) + 0.1)
    pose.correct_side((0.0, 0.0), heading, LIDAR_X * math.sin(0.1), LIDAR_X, SIDE_LIMIT)
    assert (pose.x, pose.y, pose.yaw) == pytest.approx((0.0, 0.0, yaw_of(heading) + 0.1))


@pytest.mark.parametrize('heading', Heading)
def test_offset_to_the_left_moves_the_pose_left(heading):
    pose = Pose(0.0, 0.0, yaw_of(heading))
    pose.correct_side((0.0, 0.0), heading, 0.004, LIDAR_X, SIDE_LIMIT)
    assert pose.to_go((0.0, 0.0), heading)[1] == pytest.approx(0.0008)


@pytest.mark.parametrize('offset', [0.016, -0.016])
def test_one_wild_reading_hardly_moves_the_pose(offset):
    # In Gazebo a side beam that met the end of a wall read 0.100 instead of 0.084.
    pose = Pose(0.0, 0.0, yaw_of(Heading.E))
    pose.correct_side((0.0, 0.0), Heading.E, offset, LIDAR_X, SIDE_LIMIT)
    assert abs(pose.y) < 0.0015
    assert abs(pose.yaw) < math.radians(1)


@pytest.mark.parametrize('offset', [0.016, -0.016])
def test_the_side_limit_bounds_what_one_reading_changes(offset):
    pose = Pose(0.0, 0.0, yaw_of(Heading.E))
    pose.correct_side((0.0, 0.0), Heading.E, offset, LIDAR_X, 0.0025)
    sign = math.copysign(1, offset)
    assert (pose.y, pose.yaw) == pytest.approx((sign * 0.0005, sign * 0.005))
