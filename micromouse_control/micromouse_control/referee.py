"""
The referee: times the run by the true pose and reports the result.

It alone reads /ground_truth, and nothing it publishes affects driving.
"""
import math

from micromouse_control.spin import spin
from micromouse_core.mission import Phase, RUNNING
from micromouse_msgs.msg import KnownMaze, RunResult
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time

PARAMETERS = {
    'maze': Parameter.Type.STRING,
    'robot': Parameter.Type.STRING,
    'algorithm': Parameter.Type.STRING,
    'start_x': Parameter.Type.INTEGER,
    'start_y': Parameter.Type.INTEGER,
    'goal_x': Parameter.Type.INTEGER_ARRAY,
    'goal_y': Parameter.Type.INTEGER_ARRAY,
    'cell_size': Parameter.Type.DOUBLE,
}


class RunClock:
    """
    The search time and the speed run time, from the cells the mouse truly passes.

    The search runs from first leaving the start cell to first entering a goal. After that,
    each departure from the start begins a speed run; the first to reach a goal counts.
    """

    def __init__(self, start, goals):
        self.search_time = None
        self.speed_run_time = None
        self.visited = set()
        self._start = start
        self._goals = goals
        self._at_start = True
        # When the run now being timed left the start.
        self._since = None

    def update(self, time, cell):
        self.visited.add(cell)
        if cell == self._start:
            self._at_start = True
            return
        # Going back through the start does not restart the search, only a speed run.
        if self._at_start and (self.search_time is not None or self._since is None):
            self._since = time
        self._at_start = False
        if cell in self._goals and self._since is not None:
            if self.search_time is None:
                self.search_time = time - self._since
            elif self.speed_run_time is None:
                self.speed_run_time = time - self._since
            self._since = None


class Referee(Node):

    def __init__(self, **options):
        super().__init__('referee', **options)
        # No defaults: a missing parameter stops the node at once.
        for name, kind in PARAMETERS.items():
            self.declare_parameter(name, kind)
        self.values = {name: self.get_parameter(name).value for name in PARAMETERS}

        self.clock = RunClock((self.values['start_x'], self.values['start_y']),
                              set(zip(self.values['goal_x'], self.values['goal_y'])))
        self.speed_run_seen = False
        self.over = False

        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.sender = self.create_publisher(RunResult, '/run_result', latched)
        self.create_subscription(Odometry, '/ground_truth', self._on_truth, 10)
        # 10 and not 1, so that the SPEED_RUN message is not skipped.
        self.create_subscription(KnownMaze, '/known_maze', self._on_known_maze, QoSProfile(
            depth=10, reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def _on_truth(self, odometry):
        place, size = odometry.pose.pose.position, self.values['cell_size']
        self.clock.update(Time.from_msg(odometry.header.stamp).nanoseconds / 1e9,
                          (math.floor(place.x / size), math.floor(place.y / size)))

    def _on_known_maze(self, message):
        phase = Phase[message.phase]
        if phase == Phase.SPEED_RUN:
            self.speed_run_seen = True
        if phase in RUNNING or self.over:
            return
        self.over = True
        outcome = phase.name
        # The mouse may only believe that it arrived; the true time proves it.
        proof = self.clock.speed_run_time if self.speed_run_seen else self.clock.search_time
        if phase == Phase.FINISHED and proof is None:
            outcome = 'LOST'
        self._report(outcome, len(message.path_x) - 1 if outcome == 'FINISHED' else 0)

    def _report(self, outcome, path_length):
        result = RunResult(
            maze=self.values['maze'], robot=self.values['robot'],
            algorithm=self.values['algorithm'], outcome=outcome,
            search_time=_or_minus_one(self.clock.search_time),
            speed_run_time=_or_minus_one(self.clock.speed_run_time),
            cells_visited=len(self.clock.visited), path_length=path_length)
        log = self.get_logger()
        log.info(f'run over: {outcome} (maze {result.maze}, robot {result.robot}, '
                 f'algorithm {result.algorithm})')
        log.info(f'search time {_seconds(self.clock.search_time)}, '
                 f'speed run time {_seconds(self.clock.speed_run_time)}')
        log.info(f'{result.cells_visited} cells visited, path of {path_length} moves')
        self.sender.publish(result)


def _or_minus_one(duration):
    return -1.0 if duration is None else duration


def _seconds(duration):
    return '-' if duration is None else f'{duration:.2f} s'


def main():
    spin(Referee)
