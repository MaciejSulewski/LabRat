"""
The navigator: runs the mission, walls in and /move goals out.

It is told the size of the maze, the start and the goal cells, and learns the walls from
/walls. It publishes what it knows as /known_maze and, for RViz, as markers.
"""
from micromouse_control.markers import maze_markers
from micromouse_control.spin import spin
from micromouse_core.algorithms import load_algorithm
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, neighbour
from micromouse_core.mission import Mission, Phase
from micromouse_msgs.action import Move
from micromouse_msgs.msg import KnownMaze, Walls
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from visualization_msgs.msg import MarkerArray

PARAMETERS = {
    'width': Parameter.Type.INTEGER,
    'height': Parameter.Type.INTEGER,
    'start_x': Parameter.Type.INTEGER,
    'start_y': Parameter.Type.INTEGER,
    'start_heading': Parameter.Type.INTEGER,
    'goal_x': Parameter.Type.INTEGER_ARRAY,
    'goal_y': Parameter.Type.INTEGER_ARRAY,
    'algorithm': Parameter.Type.STRING,
    'cell_size': Parameter.Type.DOUBLE,
    'time_limit': Parameter.Type.DOUBLE,
}

# The states of the node.
WAITING, MOVING, OVER = 'waiting', 'moving', 'over'
# A move gives a result and a /walls message; after one, the other may take this long (s).
OTHER_HALF_LIMIT = 3.0


class Navigator(Node):

    def __init__(self, **options):
        super().__init__('navigator', **options)
        # No defaults: a missing parameter stops the node at once.
        for name, kind in PARAMETERS.items():
            self.declare_parameter(name, kind)
        self.values = {name: self.get_parameter(name).value for name in PARAMETERS}
        self.mission = Mission(
            load_algorithm(self.values['algorithm']), self.values['width'],
            self.values['height'], (self.values['start_x'], self.values['start_y']),
            Heading(self.values['start_heading']),
            set(zip(self.values['goal_x'], self.values['goal_y'])))

        self.state = WAITING
        # The /walls messages since the last goal, by cell.
        self.walls = {}
        # The cell the present move should reach, and the one its result names.
        self.target = self.mission.cell
        self.reached = None
        self.heading = self.mission.heading
        self.first_half_time = None
        self.start_time = None
        self.logged_phase = None

        latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.known_sender = self.create_publisher(KnownMaze, '/known_maze', latched)
        self.markers_sender = self.create_publisher(
            MarkerArray, '/known_maze_markers', latched)
        # 10 and not 1: a late message of the cell before must not push out the new one.
        self.create_subscription(Walls, '/walls', self._on_walls, QoSProfile(
            depth=10, reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.client = ActionClient(self, Move, '/move')
        # On the node's clock, so the limits are in simulated seconds.
        self.create_timer(0.1, self._advance)

    def destroy_node(self):
        # Node does not do this.
        self.client.destroy()
        super().destroy_node()

    # What comes in

    def _on_walls(self, message):
        self.walls[message.x, message.y] = message
        self._advance()

    def _on_goal_response(self, future):
        if self.state == OVER:
            return
        handle = future.result()
        if handle.accepted:
            handle.get_result_async().add_done_callback(self._on_result)
        else:
            self._give_up('motion rejected the goal')

    def _on_result(self, future):
        if self.state == OVER:
            return
        result = future.result().result
        if result.success:
            self.reached = (result.x, result.y)
            self._advance()
        else:
            self._give_up(f'the move failed at cell ({result.x}, {result.y})')

    # What happens next

    def _advance(self):
        """Start, go on or end the run, according to what has come in and the time."""
        if self.state == OVER:
            return
        now = self.get_clock().now().nanoseconds / 1e9
        # The simulated time is 0 until its first tick.
        if self.start_time is None and now:
            self.start_time = now
        if self.start_time is not None and now - self.start_time >= self.values['time_limit']:
            self.mission.stop(Phase.TIMEOUT)
            self._end()
            return
        cell = self.reached or self.target
        walls = self.walls.get(cell)
        if self.state == WAITING:
            if walls and self.client.server_is_ready():
                self._step(walls)
        elif walls and self.reached:
            self.mission.arrived(cell, self.heading)
            self._step(walls)
        elif walls or self.reached:
            if self.first_half_time is None:
                self.first_half_time = now
            elif now - self.first_half_time >= OTHER_HALF_LIMIT:
                missing = 'result of the move' if walls else f'/walls for cell {cell}'
                self._give_up(f'no {missing} within {OTHER_HALF_LIMIT:.0f} s')

    def _step(self, walls):
        """Take in the walls of the cell the mouse is in and send the next move."""
        sensed = {side: Wall(walls.walls[side]) for side in Heading}
        for side in self.mission.sense(sensed):
            self.get_logger().warning(
                f'wall {side.name} of cell {self.mission.cell} contradicts an earlier reading')
        move = self.mission.next_move()
        if move is None:
            self._end()
            return
        # Before the goal, so that the phase the move is made in is always published.
        self._publish()
        self._send(move)

    def _send(self, move):
        self.state = MOVING
        self.heading = move.heading
        self.target = self.mission.cell
        for _ in range(move.cells):
            self.target = neighbour(self.target, move.heading)
        self.reached = None
        self.first_half_time = None
        self.walls.clear()
        goal = Move.Goal(heading=move.heading, cells=move.cells, fast=move.fast)
        self.client.send_goal_async(goal).add_done_callback(self._on_goal_response)

    def _give_up(self, reason):
        self.get_logger().error(f'{reason}: the mouse is stuck')
        self.mission.stop(Phase.STUCK)
        self._end()

    def _end(self):
        # No goal is sent from here on; a move under way ends by itself.
        self.state = OVER
        self._publish()

    # What goes out

    def _publish(self):
        mission = self.mission
        if mission.phase != self.logged_phase:
            self.logged_phase = mission.phase
            self.get_logger().info(f'phase {mission.phase.name}')
        width, height = self.values['width'], self.values['height']
        cells = [(x, y) for y in range(height) for x in range(width)]
        values = mission.cell_values()
        path = mission.speed_path or mission.search_path
        message = KnownMaze(
            width=width, height=height, phase=mission.phase.name,
            walls=[mission.known.get(cell, side) for cell in cells for side in Heading],
            values=[values.get(cell, -1) for cell in cells],
            path_x=[x for x, _ in path], path_y=[y for _, y in path])
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = 'map'
        self.known_sender.publish(message)
        self.markers_sender.publish(maze_markers(message, self.values['cell_size']))


def main():
    spin(Navigator)
