from types import SimpleNamespace

from micromouse_core.algorithms import flood_fill, load_algorithm
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, load_maze, maze_names, neighbour, parse_maze
from micromouse_core.mission import AlgorithmError, Mission, Move, Phase
from micromouse_core.solve import solve
import pytest


def stand_in(next_heading, name='stand_in'):
    return SimpleNamespace(__name__=name, next_heading=next_heading)


def corridor(algorithm=flood_fill):
    """Return a mission in a 3x1 corridor: start in the west, goal in the east."""
    return Mission(algorithm, 3, 1, (0, 0), Heading.E, {(2, 0)})


def drive(mission):
    """Carry out one move in the corridor, sensing first."""
    mission.sense({})
    move = mission.next_move()
    cell = mission.cell
    for _ in range(move.cells):
        cell = neighbour(cell, move.heading)
    mission.sense({side: Wall.OPEN for side in (Heading.E, Heading.W)
                   if 0 <= neighbour(mission.cell, side)[0] < 3})
    mission.arrived(cell, move.heading)
    return move


def test_search_return_and_speed_run_in_a_corridor():
    mission = corridor()
    assert mission.phase == Phase.SEARCH
    assert drive(mission) == Move(Heading.E, 1, False)
    assert drive(mission) == Move(Heading.E, 1, False)
    assert mission.phase == Phase.RETURN
    drive(mission)
    drive(mission)
    assert mission.phase == Phase.SPEED_RUN
    assert drive(mission) == Move(Heading.E, 2, True)
    assert mission.phase == Phase.FINISHED
    assert mission.next_move() is None
    assert mission.speed_path == [(0, 0), (1, 0), (2, 0)]
    assert mission.search_path == [(0, 0), (1, 0), (2, 0)]
    assert mission.visited == {(0, 0), (1, 0), (2, 0)}


def test_sense_reports_contradictions_and_ignores_unknown():
    mission = corridor()
    assert mission.sense({Heading.E: Wall.OPEN, Heading.W: Wall.UNKNOWN}) == []
    assert mission.sense({Heading.E: Wall.UNKNOWN}) == []
    assert mission.known.get((0, 0), Heading.E) == Wall.OPEN
    assert mission.known.get((0, 0), Heading.W) == Wall.WALL
    assert mission.sense({Heading.E: Wall.WALL}) == [Heading.E]


def test_no_way_ends_the_run():
    mission = corridor()
    mission.sense({Heading.E: Wall.WALL})
    assert mission.next_move() is None
    assert mission.phase == Phase.NO_ROUTE


def test_stop_ends_the_run():
    mission = corridor()
    mission.stop(Phase.STUCK)
    assert mission.next_move() is None
    assert mission.phase == Phase.STUCK


def raise_error(*args):
    raise KeyError('oops')


@pytest.mark.parametrize('answer, reason', [
    (lambda *args: Heading.N, 'known wall'),
    (lambda *args: 1, 'not a Heading'),
    (raise_error, 'oops'),
])
def test_a_bad_algorithm_is_named_in_the_error(answer, reason):
    with pytest.raises(AlgorithmError, match=f'"broken".*{reason}'):
        corridor(stand_in(answer, 'broken')).next_move()


def test_a_speed_run_that_goes_in_circles_times_out():
    def next_heading(known, cell, heading, targets):
        if mission.phase != Phase.SPEED_RUN:
            return flood_fill.next_heading(known, cell, heading, targets)
        return Heading.E if cell == (0, 0) else Heading.W

    mission = corridor(stand_in(next_heading, 'circler'))
    for _ in range(4):
        drive(mission)
    assert mission.next_move() is None
    assert mission.phase == Phase.TIMEOUT


def test_no_way_in_the_speed_run_ends_the_run():
    def next_heading(known, cell, heading, targets):
        if mission.phase == Phase.SPEED_RUN:
            return None
        return flood_fill.next_heading(known, cell, heading, targets)

    mission = corridor(stand_in(next_heading))
    for _ in range(4):
        drive(mission)
    assert mission.next_move() is None
    assert mission.phase == Phase.NO_ROUTE and mission.speed_path == [(0, 0)]


# Flood fill's speed run here is two cells north, then two cells east.
TURN = ('o---o---o---o\n'
        '|         G |\n'
        'o   o   o   o\n'
        '|           |\n'
        'o   o   o   o\n'
        '| S |       |\n'
        'o---o---o---o\n')


def true_walls(maze, cell):
    return {side: Wall.WALL if maze.has_wall(cell, side) else Wall.OPEN for side in Heading}


def before_the_speed_run():
    maze = parse_maze(TURN)
    mission = Mission(flood_fill, 3, 3, maze.start, maze.start_heading, maze.goals)
    for _ in range(20):
        mission.sense(true_walls(maze, mission.cell))
        if mission.phase == Phase.SPEED_RUN:
            return mission
        move = mission.next_move()
        mission.arrived(neighbour(mission.cell, move.heading), move.heading)
    pytest.fail('the speed run never started')


def test_the_speed_path_is_the_cells_really_driven():
    mission = before_the_speed_run()
    assert mission.speed_path == [(0, 0)]
    assert mission.next_move() == Move(Heading.N, 2, True)
    assert mission.next_move() == Move(Heading.N, 2, True)
    mission.arrived((0, 2), Heading.N)
    assert mission.speed_path == [(0, 0), (0, 1), (0, 2)]
    assert mission.next_move() == Move(Heading.E, 2, True)


def test_arriving_in_the_same_cell_counts_it_once_in_the_speed_path():
    mission = before_the_speed_run()
    mission.next_move()
    mission.arrived(mission.cell, Heading.N)
    assert mission.speed_path == [(0, 0)]


def test_a_wrong_arrival_is_planned_from_where_the_mouse_is():
    mission = before_the_speed_run()
    mission.next_move()
    mission.arrived((0, 1), Heading.N)
    assert mission.speed_path == [(0, 0), (0, 1)]
    assert mission.next_move() == Move(Heading.N, 1, True)


def test_a_wall_sensed_on_the_planned_way_changes_the_plan():
    mission = before_the_speed_run()
    mission.next_move()
    mission.arrived((0, 2), Heading.N)
    assert mission.sense({Heading.E: Wall.WALL}) == [Heading.E]
    assert mission.next_move() == Move(Heading.S, 1, True)


def test_cells_crossed_by_a_straight_count_as_visited():
    mission = corridor()
    mission.sense({Heading.E: Wall.OPEN})
    mission.arrived((2, 0), Heading.E)
    mission.sense({Heading.W: Wall.OPEN})
    mission.arrived((0, 0), Heading.W)
    assert mission.visited == {(0, 0), (2, 0)}
    assert mission.next_move() == Move(Heading.E, 2, True)
    mission.arrived((2, 0), Heading.E)
    assert mission.visited == {(0, 0), (1, 0), (2, 0)}


def test_a_side_driven_through_is_open():
    mission = corridor()
    for _ in range(4):
        mission.sense(dict.fromkeys(Heading, Wall.UNKNOWN))
        move = mission.next_move()
        mission.arrived(neighbour(mission.cell, move.heading), move.heading)
    assert mission.next_move() == Move(Heading.E, 2, True)


@pytest.mark.parametrize('end', [Phase.FINISHED, Phase.NO_ROUTE, Phase.STUCK, Phase.TIMEOUT])
def test_stop_cannot_change_a_run_that_is_over(end):
    mission = corridor()
    mission.stop(end)
    mission.stop(Phase.STUCK if end != Phase.STUCK else Phase.TIMEOUT)
    assert mission.phase == end


@pytest.mark.parametrize('name', maze_names())
def test_flood_fill_finishes_every_maze_on_a_shortest_path(name):
    maze = load_maze(name)
    mission = solve(maze, flood_fill)
    assert mission.phase == Phase.FINISHED and mission.cell in maze.goals

    # Breadth-first search over what the mouse knows, independent of flood_fill.
    known = mission.known.known_only()
    frontier, seen, steps = [maze.start], {maze.start}, 0
    while not set(frontier) & maze.goals:
        assert frontier, 'no way to a goal over the known walls'
        steps += 1
        frontier = [beyond for cell in frontier for side in Heading
                    if known.get(cell, side) == Wall.OPEN
                    and (beyond := neighbour(cell, side)) not in seen]
        seen.update(frontier)
    assert len(mission.speed_path) - 1 == steps
    assert mission.speed_path[0] == maze.start and mission.speed_path[-1] in maze.goals


@pytest.mark.parametrize('name, phase', [
    ('tiny', Phase.FINISHED), ('simple', Phase.FINISHED), ('island', Phase.TIMEOUT)])
def test_wall_follower_has_no_speed_run_and_fails_on_the_island(name, phase):
    maze = load_maze(name)
    mission = solve(maze, load_algorithm('wall_follower'))
    assert mission.phase == phase
    assert (mission.cell in maze.goals) == (phase == Phase.FINISHED)
    assert mission.speed_path == []


@pytest.mark.parametrize('name', maze_names())
def test_an_algorithm_only_sees_walls_of_visited_cells(name):
    maze = load_maze(name)
    phases = set()

    def inside(cell):
        return 0 <= cell[0] < maze.width and 0 <= cell[1] < maze.height

    def spy(known, cell, heading, targets):
        phases.add(mission.phase)
        for x in range(maze.width):
            for y in range(maze.height):
                for side in Heading:
                    beyond = neighbour((x, y), side)
                    if not inside(beyond) or {(x, y), beyond} & mission.visited:
                        continue
                    speed = mission.phase == Phase.SPEED_RUN
                    assert known.get((x, y), side) == (Wall.WALL if speed else Wall.UNKNOWN)
        return flood_fill.next_heading(known, cell, heading, targets)

    mission = Mission(stand_in(spy), maze.width, maze.height, maze.start, maze.start_heading,
                      maze.goals)
    # Three phases of at most 4 * width * height moves each, as in solve.
    for _ in range(12 * maze.width * maze.height):
        mission.sense(true_walls(maze, mission.cell))
        move = mission.next_move()
        if move is None:
            break
        cell = mission.cell
        for _ in range(move.cells):
            cell = neighbour(cell, move.heading)
        mission.arrived(cell, move.heading)
    assert mission.phase == Phase.FINISHED
    assert phases == {Phase.SEARCH, Phase.RETURN, Phase.SPEED_RUN}


def test_the_search_on_simple_takes_wrong_turns():
    mission = solve(load_maze('simple'), flood_fill)
    assert mission.phase == Phase.FINISHED
    assert len(mission.search_path) - len(mission.speed_path) >= 8


def test_cell_values_lead_to_the_goal_and_then_back_to_the_start():
    mission = corridor()
    assert mission.cell_values() == {(2, 0): 0, (1, 0): 1, (0, 0): 2}
    drive(mission)
    drive(mission)
    assert mission.phase == Phase.RETURN
    assert mission.cell_values() == {(0, 0): 0, (1, 0): 1, (2, 0): 2}


@pytest.mark.parametrize('end', [Phase.NO_ROUTE, Phase.STUCK, Phase.TIMEOUT])
def test_cell_values_of_a_run_that_ended_on_the_way_back_still_lead_to_the_start(end):
    mission = corridor()
    drive(mission)
    drive(mission)
    assert mission.phase == Phase.RETURN
    mission.stop(end)
    assert mission.cell_values() == {(0, 0): 0, (1, 0): 1, (2, 0): 2}


def test_cell_values_of_the_speed_run_use_only_the_known_walls():
    # Two rows, and the mouse only ever drives along the southern one.
    mission = Mission(flood_fill, 3, 2, (0, 0), Heading.E, {(2, 0)})
    for cell, heading in (((1, 0), Heading.E), ((2, 0), Heading.E)):
        mission.arrived(cell, heading)
    assert len(mission.cell_values()) == 6
    for cell, heading in (((1, 0), Heading.W), ((0, 0), Heading.W)):
        mission.arrived(cell, heading)
    assert mission.phase == Phase.SPEED_RUN
    # A cell behind unknown walls has no number.
    values = {(2, 0): 0, (1, 0): 1, (0, 0): 2}
    assert mission.cell_values() == values
    # A run that ends here keeps showing the numbers of the speed run.
    mission.stop(Phase.STUCK)
    assert mission.cell_values() == values


def test_an_algorithm_without_cell_values_has_none():
    assert corridor(stand_in(flood_fill.next_heading)).cell_values() == {}


def test_a_broken_cell_values_is_named_in_the_error():
    algorithm = stand_in(flood_fill.next_heading, 'broken')
    algorithm.cell_values = raise_error
    with pytest.raises(AlgorithmError, match='"broken".*oops'):
        corridor(algorithm).cell_values()


@pytest.mark.parametrize('answer', [
    None, {(0, 0): 1.5}, {(0, 0): 'far'}, {(0, 0): 2**31}, {(0, 0): -2**31 - 1}])
def test_cell_values_no_message_can_carry_are_named_in_the_error(answer):
    algorithm = stand_in(flood_fill.next_heading, 'broken')
    algorithm.cell_values = lambda known, targets: answer
    with pytest.raises(AlgorithmError, match='"broken"'):
        corridor(algorithm).cell_values()
