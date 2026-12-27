"""Where the mouse thinks it is, moved by odometry and corrected by the walls."""
import math

from micromouse_core.maze import Heading, STEPS, yaw_of

# How much of a difference between a scan and the pose is believed at once.
SIDE_TRUST = 0.2
# rad per metre. Less leaves a heading error after two cells, more passes more lidar noise on.
YAW_TRUST = 2.0
FRONT_TRUST = 0.2
# The most one side reading can differ (m). A beam that meets the end of a wall reads up to
# 16 mm too much, and after the last wall no other reading would repair the pose.
SIDE_LIMIT = 0.005


def angle_between(target: float, yaw: float) -> float:
    """Return the turn from yaw to target the short way, in [-pi, pi]."""
    return math.remainder(target - yaw, math.tau)


class Pose:
    """Where the mouse thinks it is: the axle in the map, and its yaw."""

    def __init__(self, x: float, y: float, yaw: float):
        self.x = x
        self.y = y
        self.yaw = yaw

    def advance(self, distance: float):
        self.x += distance * math.cos(self.yaw)
        self.y += distance * math.sin(self.yaw)

    def to_go(self, target: tuple[float, float], heading: Heading) -> tuple[float, float]:
        """Return (metres to drive to target, metres left of the line through it)."""
        dx, dy = STEPS[heading]
        x, y = self.x - target[0], self.y - target[1]
        return -(x * dx + y * dy), y * dx - x * dy

    def correct_side(self, target, heading: Heading, offset: float, lidar_x: float):
        """Pull the pose towards a side offset measured by the sensor."""
        left = self.to_go(target, heading)[1]
        error = angle_between(self.yaw, yaw_of(heading))
        difference = offset - (left + lidar_x * math.sin(error))
        difference = max(-SIDE_LIMIT, min(SIDE_LIMIT, difference))
        self._move_left(heading, SIDE_TRUST * difference)
        # Further left than predicted: the mouse points more to the left than it thinks.
        self.yaw += YAW_TRUST * difference

    def correct_front(self, target, heading: Heading, error: float):
        """Pull the pose towards the distance to go measured from the front wall."""
        self.move_along(heading, FRONT_TRUST * (self.to_go(target, heading)[0] - error))

    def move_along(self, heading: Heading, distance: float):
        dx, dy = STEPS[heading]
        self.x += distance * dx
        self.y += distance * dy

    def _move_left(self, heading, distance):
        dx, dy = STEPS[heading]
        self.x -= distance * dy
        self.y += distance * dx
