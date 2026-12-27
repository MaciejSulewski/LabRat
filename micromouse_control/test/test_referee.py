"""The run clock alone, then the referee node against fake publishers on one executor."""
import time

from micromouse_control.referee import Referee, RunClock
from micromouse_msgs.msg import KnownMaze, RunResult
from nav_msgs.msg import Odometry
import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time

CELL = 0.18
LATCHED = QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
PARAMETERS = {'maze': 'a_maze', 'robot': 'classic', 'algorithm': 'flood', 'start_x': 0,
              'start_y': 0, 'goal_x': [2, 2], 'goal_y': [0, 1], 'cell_size': CELL}


def clock_after(*updates):
    clock = RunClock((0, 0), {(2, 0), (2, 1)})
    for moment, cell in updates:
        clock.update(moment, cell)
    return clock


def test_both_times():
    clock = clock_after((0.0, (0, 0)), (5.0, (0, 0)), (6.0, (1, 0)), (8.0, (2, 0)),
                        (9.0, (1, 0)), (10.0, (0, 0)), (12.0, (1, 0)), (12.5, (2, 1)))
    assert clock.search_time == pytest.approx(2.0)
    assert clock.speed_run_time == pytest.approx(0.5)
    assert clock.visited == {(0, 0), (1, 0), (2, 0), (2, 1)}


def test_the_search_counts_from_the_first_departure():
    clock = clock_after((0.0, (0, 0)), (1.0, (1, 0)), (3.0, (0, 0)), (5.0, (1, 0)),
                        (9.0, (2, 0)))
    assert clock.search_time == pytest.approx(8.0)
    assert clock.speed_run_time is None


def test_no_goal_no_times():
    clock = clock_after((0.0, (0, 0)), (1.0, (1, 0)), (2.0, (0, 0)), (3.0, (1, 0)))
    assert clock.search_time is None
    assert clock.speed_run_time is None


def test_a_speed_run_needs_the_start():
    clock = clock_after((0.0, (0, 0)), (1.0, (1, 0)), (2.0, (2, 0)), (3.0, (2, 0)),
                        (4.0, (1, 0)), (5.0, (2, 1)))
    assert clock.search_time == pytest.approx(1.0)
    assert clock.speed_run_time is None


def test_later_runs_change_nothing():
    clock = clock_after((0.0, (0, 0)), (1.0, (1, 0)), (2.0, (2, 0)), (3.0, (0, 0)),
                        (4.0, (1, 0)), (6.0, (2, 0)), (7.0, (0, 0)), (8.0, (1, 0)),
                        (20.0, (2, 0)))
    assert clock.search_time == pytest.approx(1.0)
    assert clock.speed_run_time == pytest.approx(2.0)


class FakeWorld(Node):

    def __init__(self):
        super().__init__('fake_world')
        self.results = []
        self.truth = self.create_publisher(Odometry, '/ground_truth', 10)
        self.known = self.create_publisher(KnownMaze, '/known_maze', LATCHED)
        self.create_subscription(RunResult, '/run_result', self.results.append, LATCHED)

    def spin_for(self, duration):
        end = time.monotonic() + duration
        while time.monotonic() < end:
            self.executor.spin_once(timeout_sec=0.01)

    def spin_until(self, condition, limit=5):
        end = time.monotonic() + limit
        while not condition():
            assert time.monotonic() < end, 'nothing happened in time'
            self.executor.spin_once(timeout_sec=0.05)

    def drive(self, *updates):
        """Publish the true place, in the middle of the given cell, at the given times."""
        for moment, (x, y) in updates:
            odometry = Odometry()
            odometry.header.stamp = Time(seconds=moment).to_msg()
            odometry.pose.pose.position.x = (x + 0.5) * CELL
            odometry.pose.pose.position.y = (y + 0.5) * CELL
            self.truth.publish(odometry)
            self.spin_for(0.05)

    def say(self, phase, path=((0, 0), (1, 0), (2, 0))):
        self.known.publish(KnownMaze(width=3, height=2, phase=phase,
                                     path_x=[x for x, _ in path],
                                     path_y=[y for _, y in path]))
        self.spin_for(0.1)


@pytest.fixture
def world():
    """Return the fake world with the referee on the same executor."""
    # Its own domain: colcon runs other tests at the same time.
    with rclpy.init(domain_id=102):
        executor = SingleThreadedExecutor()
        fake = FakeWorld()
        referee = Referee(parameter_overrides=[
            Parameter(name, value=value) for name, value in PARAMETERS.items()])
        executor.add_node(fake)
        executor.add_node(referee)
        fake.spin_until(lambda: fake.truth.get_subscription_count()
                        and fake.known.get_subscription_count()
                        and referee.sender.get_subscription_count())
        yield fake
        executor.shutdown()
        referee.destroy_node()
        fake.destroy_node()


SEARCHED = ((1.0, (0, 0)), (2.0, (1, 0)), (5.0, (2, 0)), (6.0, (1, 0)), (7.0, (0, 0)))


def the_result(world):
    world.spin_until(lambda: world.results)
    assert len(world.results) == 1
    return world.results[0]


def test_a_good_run(world):
    world.say('SEARCH')
    world.drive(*SEARCHED)
    world.say('RETURN')
    world.say('SPEED_RUN')
    world.drive((10.0, (1, 0)), (11.5, (2, 0)))
    assert not world.results
    world.say('FINISHED')
    result = the_result(world)
    assert (result.maze, result.robot, result.algorithm) == ('a_maze', 'classic', 'flood')
    assert result.outcome == 'FINISHED'
    assert (result.search_time, result.speed_run_time) == pytest.approx((3.0, 1.5))
    assert (result.cells_visited, result.path_length) == (3, 2)


def test_finished_but_never_in_the_goal_is_lost(world):
    world.drive((1.0, (0, 0)), (2.0, (1, 0)))
    world.say('FINISHED')
    result = the_result(world)
    assert result.outcome == 'LOST'
    assert (result.search_time, result.speed_run_time) == (-1.0, -1.0)
    assert (result.cells_visited, result.path_length) == (2, 0)


def test_a_speed_run_that_ends_beside_the_goal_is_lost(world):
    world.drive(*SEARCHED)
    world.say('SPEED_RUN')
    world.drive((10.0, (1, 0)), (11.0, (1, 1)))
    world.say('FINISHED')
    result = the_result(world)
    assert result.outcome == 'LOST'
    assert result.search_time == pytest.approx(3.0)
    assert (result.speed_run_time, result.path_length) == (-1.0, 0)


def test_without_a_speed_run_the_search_time_is_enough(world):
    world.drive((1.0, (0, 0)), (2.0, (1, 0)), (5.0, (2, 0)))
    world.say('FINISHED')
    result = the_result(world)
    assert result.outcome == 'FINISHED'
    assert (result.search_time, result.speed_run_time) == (3.0, -1.0)
    assert result.path_length == 2


def test_timeout_is_passed_on_and_only_one_result_is_sent(world):
    world.drive((1.0, (0, 0)), (2.0, (1, 0)))
    world.say('TIMEOUT')
    assert the_result(world).outcome == 'TIMEOUT'
    world.say('STUCK')
    world.say('TIMEOUT')
    assert len(world.results) == 1
