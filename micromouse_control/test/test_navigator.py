"""The navigator node against a fake motion node that answers from a maze given as text."""
import os
import signal
import subprocess
import sys
import time

from micromouse_control import navigator
from micromouse_control.navigator import Navigator
from micromouse_core.algorithms import flood_fill
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, neighbour, parse_maze
from micromouse_core.mission import AlgorithmError
from micromouse_msgs.action import Move
from micromouse_msgs.msg import KnownMaze, Walls
import pytest
from rcl_interfaces.msg import Log
import rclpy
from rclpy.action import ActionServer, GoalResponse
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from rosgraph_msgs.msg import Clock
from visualization_msgs.msg import MarkerArray

# Its own domain: colcon runs other tests at the same time.
DOMAIN = 103
LATCHED = QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)

# Wider than high, with a turn on the way and two goal cells.
SMALL = ('o---o---o---o\n'
         '|         G |\n'
         'o   o---o   o\n'
         '| S |     G |\n'
         'o---o---o---o\n')
CORRIDOR = ('o---o---o---o\n'
            '| S       G |\n'
            'o---o---o---o\n')
# The first tick of the clock; the time limit counts from here, not from 0.
FIRST_TICK = 100.0


def parameters(text, algorithm='flood_fill', time_limit=1000.0):
    maze = parse_maze(text)
    goals = sorted(maze.goals)
    return {'width': maze.width, 'height': maze.height, 'start_x': maze.start[0],
            'start_y': maze.start[1], 'start_heading': int(maze.start_heading),
            'goal_x': [x for x, _ in goals], 'goal_y': [y for _, y in goals],
            'algorithm': algorithm, 'cell_size': 0.18, 'time_limit': time_limit,
            'use_sim_time': True}


class FakeMotion(Node):
    """Accept /move goals; the test decides when /walls and the result go out."""

    def __init__(self, text):
        super().__init__('fake_motion')
        self.maze = parse_maze(text)
        self.cell = self.maze.start
        self.previous = None
        self.goals = []
        self.reject = False
        self.done = None
        self.time = FIRST_TICK
        self.known, self.markers, self.logs = [], [], []
        self.walls_sender = self.create_publisher(Walls, '/walls', LATCHED)
        self.clock_sender = self.create_publisher(Clock, '/clock', 10)
        self.create_subscription(KnownMaze, '/known_maze', self.known.append, LATCHED)
        self.create_subscription(MarkerArray, '/known_maze_markers', self.markers.append,
                                 LATCHED)
        self.create_subscription(Log, '/rosout', self.logs.append, 100)
        self.server = ActionServer(
            self, Move, '/move', self._execute, goal_callback=self._on_goal,
            handle_accepted_callback=self._on_accepted)

    def destroy_node(self):
        self.server.destroy()
        super().destroy_node()

    def _on_goal(self, goal):
        self.goals.append(goal)
        return GoalResponse.REJECT if self.reject else GoalResponse.ACCEPT

    def _on_accepted(self, handle):
        self.done = self.executor.create_future()
        handle.execute()

    async def _execute(self, handle):
        success = await self.done
        if success:
            handle.succeed()
        else:
            handle.abort()
        return Move.Result(success=success, x=self.cell[0], y=self.cell[1])

    def true_walls(self, cell):
        return [Wall.WALL if self.maze.has_wall(cell, side) else Wall.OPEN for side in Heading]

    def send_walls(self, cell=None, walls=None):
        cell = self.cell if cell is None else cell
        message = Walls(x=cell[0], y=cell[1], walls=walls or self.true_walls(cell))
        self.walls_sender.publish(message)

    def drive(self):
        """Carry out the latest goal, without telling anyone yet."""
        goal = self.goals[-1]
        self.previous = self.cell
        for _ in range(goal.cells):
            assert not self.maze.has_wall(self.cell, Heading(goal.heading)), 'drove into a wall'
            self.cell = neighbour(self.cell, Heading(goal.heading))

    def finish(self, success=True):
        self.done.set_result(success)

    def logged(self, level):
        return [log.msg for log in self.logs if log.name == 'navigator' and log.level == level]

    def phase(self):
        return self.known[-1].phase if self.known else None


class World:
    """The fake motion and the navigator, each on its own executor so one can be held."""

    def __init__(self):
        self.fake = self.node = None
        self.executors = []

    def start(self, text=CORRIDOR, **options):
        self.fake = FakeMotion(text)
        self.node = Navigator(parameter_overrides=[
            Parameter(name, value=value)
            for name, value in parameters(text, **options).items()])
        for node in (self.fake, self.node):
            self.executors.append(SingleThreadedExecutor())
            self.executors[-1].add_node(node)
        self.spin_until(lambda: self.fake.walls_sender.get_subscription_count()
                        and self.fake.clock_sender.get_subscription_count()
                        and self.node.known_sender.get_subscription_count()
                        and self.node.markers_sender.get_subscription_count()
                        and self.node.client.server_is_ready())
        self.advance(0.0)
        return self.fake

    def spin(self):
        for executor in self.executors:
            executor.spin_once(timeout_sec=0.005)

    def spin_for(self, duration=0.2):
        end = time.monotonic() + duration
        while time.monotonic() < end:
            self.spin()

    def spin_until(self, condition, limit=5):
        end = time.monotonic() + limit
        while not condition():
            assert time.monotonic() < end, 'nothing happened in time'
            self.spin()

    def advance(self, duration):
        """Move the simulated clock on, in steps the node's timer can follow."""
        end = self.fake.time + duration
        while True:
            self.fake.time = min(end, self.fake.time + 0.1)
            self.fake.clock_sender.publish(Clock(clock=Time(seconds=self.fake.time).to_msg()))
            self.spin_for(0.02)
            if self.fake.time >= end:
                return

    def next_goal(self, number):
        """Wait for goal number `number`, counted from 1."""
        self.spin_until(lambda: len(self.fake.goals) == number and self.fake.done
                        and not self.fake.done.done())

    def move(self, order=('walls', 'result')):
        self.fake.drive()
        for what in order:
            if what == 'walls':
                self.fake.send_walls()
            else:
                self.fake.finish()
            self.spin_for(0.05)

    def run(self, order=('walls', 'result')):
        """Answer every goal until the run is over."""
        self.fake.send_walls()
        number = 0
        while self.fake.phase() in (None, 'SEARCH', 'RETURN', 'SPEED_RUN'):
            number += 1
            assert number < 30
            self.spin_until(lambda: self.fake.phase() == 'FINISHED'
                            or len(self.fake.goals) == number and self.fake.done
                            and not self.fake.done.done())
            if len(self.fake.goals) == number:
                self.move(order)
        self.spin_for()


@pytest.fixture
def world():
    with rclpy.init(domain_id=DOMAIN):
        made = World()
        yield made
        # Let a move that is still running end, or rclpy warns about its coroutine.
        if made.fake and made.fake.done and not made.fake.done.done():
            made.fake.finish()
            made.spin_for()
        for executor in made.executors:
            executor.shutdown()
        for node in (made.node, made.fake):
            if node:
                node.destroy_node()


@pytest.mark.parametrize('order', [('walls', 'result'), ('result', 'walls')])
def test_a_full_run(world, order):
    fake = world.start(SMALL)
    world.run(order)
    last = fake.known[-1]
    assert (last.phase, last.width, last.height) == ('FINISHED', 3, 2)
    assert (list(last.path_x), list(last.path_y)) == ([0, 0, 1, 2], [0, 1, 1, 1])
    # Four walls per cell, row by row from (0, 0).
    assert len(last.walls) == 24
    for x, y in [(0, 0), (0, 1), (1, 1), (2, 1)]:
        first = 4 * (y * 3 + x)
        assert list(last.walls[first:first + 4]) == fake.true_walls((x, y)), (x, y)
    # (1, 0) was never visited: only its sides towards visited cells are known.
    assert list(last.walls[4:8]) == [Wall.WALL, Wall.UNKNOWN, Wall.WALL, Wall.WALL]
    # Speed run numbers: (1, 0) has no known way to a goal.
    assert list(last.values) == [3, -1, 0, 2, 1, 0]
    assert [goal.fast for goal in fake.goals] == [False] * 6 + [True] * 2
    assert [(goal.heading, goal.cells) for goal in fake.goals[-2:]] == [
        (Heading.N, 1), (Heading.E, 2)]
    # One message per step, and the last phase is among them; the referee needs SPEED_RUN.
    assert [message.phase for message in fake.known] == (
        ['SEARCH'] * 3 + ['RETURN'] * 3 + ['SPEED_RUN'] * 2 + ['FINISHED'])
    assert len(fake.markers) == len(fake.known)
    assert [text for text in fake.logged(20) if text.startswith('phase')] == [
        'phase SEARCH', 'phase RETURN', 'phase SPEED_RUN', 'phase FINISHED']
    assert not fake.logged(30) and not fake.logged(40)


def test_wall_follower_stops_at_the_goal_with_no_values(world):
    fake = world.start(SMALL, algorithm='wall_follower')
    world.run()
    assert fake.phase() == 'FINISHED'
    assert not any(goal.fast for goal in fake.goals)
    assert list(fake.known[-1].values) == [-1] * 6
    assert list(fake.known[-1].path_x)[0] == 0 and len(fake.known[-1].path_x) > 1


def test_no_goal_before_the_walls_of_the_start(world):
    fake = world.start()
    world.advance(5.0)
    fake.send_walls((1, 0))
    world.spin_for()
    assert not fake.goals and not fake.known
    fake.send_walls()
    world.next_goal(1)
    assert (fake.goals[0].heading, fake.goals[0].cells, fake.goals[0].fast) == (1, 1, False)


def test_the_walls_of_the_cell_before_are_not_used(world):
    fake = world.start()
    fake.send_walls()
    world.next_goal(1)
    fake.drive()
    fake.send_walls(fake.previous)
    fake.finish()
    world.spin_for()
    assert len(fake.goals) == 1
    fake.send_walls()
    world.next_goal(2)


def test_the_walls_of_an_earlier_visit_are_not_used(world):
    fake = world.start()
    fake.send_walls()
    for number in (1, 2):
        world.next_goal(number)
        world.move()
    # Goal 3 leads back into (1, 0), where the mouse has been before.
    world.next_goal(3)
    world.move(['result'])
    assert len(fake.goals) == 3
    fake.send_walls()
    world.next_goal(4)


@pytest.mark.parametrize('sent, missing', [('result', '/walls'), ('walls', 'result')])
def test_one_half_of_a_move_without_the_other_is_stuck(world, sent, missing):
    fake = world.start()
    fake.send_walls()
    world.next_goal(1)
    # A long move is not stuck: the 3 s count from the first half.
    world.advance(10.0)
    world.move([sent])
    world.advance(2.0)
    assert fake.phase() == 'SEARCH' and not fake.logged(40)
    world.advance(1.5)
    assert fake.phase() == 'STUCK'
    assert len(fake.logged(40)) == 1 and f'no {missing}' in fake.logged(40)[0]


def test_a_failed_move_is_stuck(world):
    fake = world.start()
    fake.send_walls()
    world.next_goal(1)
    fake.finish(False)
    world.spin_until(lambda: fake.phase() == 'STUCK')
    world.spin_for()
    assert len(fake.logged(40)) == 1 and 'failed' in fake.logged(40)[0]
    assert len(fake.goals) == 1


def test_a_rejected_goal_is_stuck(world):
    fake = world.start()
    fake.reject = True
    fake.send_walls()
    world.spin_until(lambda: fake.phase() == 'STUCK')
    world.spin_for()
    assert len(fake.logged(40)) == 1 and 'rejected' in fake.logged(40)[0]
    assert len(fake.goals) == 1


def test_a_contradiction_is_warned_about(world):
    fake = world.start()
    fake.send_walls()
    world.next_goal(1)
    fake.drive()
    # The mouse has just come in through the west side.
    fake.send_walls(walls=[Wall.WALL, Wall.OPEN, Wall.WALL, Wall.WALL])
    fake.finish()
    world.next_goal(2)
    world.spin_for()
    assert len(fake.logged(30)) == 1
    assert '(1, 0)' in fake.logged(30)[0] and ' W ' in fake.logged(30)[0]


@pytest.mark.parametrize('success', [True, False])
def test_the_time_limit_ends_the_run_during_a_move(world, success):
    fake = world.start(time_limit=5.0)
    fake.send_walls()
    world.next_goal(1)
    world.advance(4.5)
    assert fake.phase() == 'SEARCH'
    world.advance(1.0)
    assert fake.phase() == 'TIMEOUT'
    messages = len(fake.known)
    # The result comes late, good or failed.
    fake.drive()
    fake.send_walls()
    fake.finish(success)
    world.advance(5.0)
    assert len(fake.goals) == 1 and len(fake.known) == messages
    assert not fake.logged(40)


@pytest.mark.parametrize('reject', [False, True])
def test_the_time_limit_ends_the_run_before_the_goal_is_answered(world, reject):
    fake = world.start(time_limit=5.0)
    fake.reject = reject
    fake.send_walls()
    navigating = world.executors[1]
    end = time.monotonic() + 5
    while world.node.state != navigator.MOVING:
        assert time.monotonic() < end
        navigating.spin_once(timeout_sec=0.05)
    # The fake motion is not spun, so the goal waits for its answer.
    fake.clock_sender.publish(Clock(clock=Time(seconds=FIRST_TICK + 6.0).to_msg()))
    while world.node.state != navigator.OVER:
        assert time.monotonic() < end
        navigating.spin_once(timeout_sec=0.05)
    world.spin_until(lambda: fake.goals)
    world.spin_for()
    if not reject:
        world.move()
        world.spin_for()
    assert [message.phase for message in fake.known] == ['SEARCH', 'TIMEOUT']
    assert len(fake.goals) == 1 and not fake.logged(40)


@pytest.mark.parametrize('moves, order', [
    (0, ()), (1, ('walls', 'result')), (1, ('result', 'walls'))])
def test_a_broken_algorithm_gets_out_of_spin(world, monkeypatch, moves, order):
    class Broken:
        __name__ = 'broken'
        asked = 0

        def next_heading(self, *args):
            if self.asked == moves:
                raise KeyError('oops')
            self.asked += 1
            return flood_fill.next_heading(*args)

    monkeypatch.setattr(navigator, 'load_algorithm', lambda name: Broken())
    fake = world.start()
    fake.send_walls()
    with pytest.raises(AlgorithmError, match='"broken".*oops'):
        if moves:
            world.next_goal(1)
            world.move(order)
        world.spin_for(2.0)


def test_ctrl_c_ends_without_a_traceback():
    values = parameters(CORRIDOR)
    options = [option for name, value in values.items()
               for option in ('-p', f'{name}:={str(value).replace(" ", "")}')]
    with rclpy.init(domain_id=DOMAIN):
        fake = FakeMotion(CORRIDOR)
        executor = SingleThreadedExecutor()
        executor.add_node(fake)
        process = subprocess.Popen(
            [sys.executable, '-c', 'from micromouse_control.navigator import main; main()',
             '--ros-args', *options], stderr=subprocess.PIPE, text=True,
            env={**os.environ, 'ROS_DOMAIN_ID': str(DOMAIN)})
        try:
            fake.send_walls()
            end = time.monotonic() + 10
            # A goal shows that the node is up and in the middle of a move.
            while not fake.goals:
                assert time.monotonic() < end and process.poll() is None
                # The node's timer runs on this clock and retries while /move is not yet known.
                fake.clock_sender.publish(Clock(clock=Time(seconds=time.monotonic()).to_msg()))
                executor.spin_once(timeout_sec=0.05)
            # Answer the goal, so that the node is waiting for the end of the move.
            for _ in range(10):
                executor.spin_once(timeout_sec=0.05)
            process.send_signal(signal.SIGINT)
            errors = process.communicate(timeout=10)[1]
        finally:
            process.kill()
            # As in the fixture: end the move before the executor goes.
            if fake.done:
                fake.finish()
                for _ in range(10):
                    executor.spin_once(timeout_sec=0.01)
            executor.shutdown()
            fake.destroy_node()
    assert process.returncode == 0, errors
    assert 'Traceback' not in errors and 'Warning' not in errors
