from types import SimpleNamespace

from micromouse_core.algorithms import flood_fill, load_algorithm
from micromouse_core.known_maze import Wall
from micromouse_core.maze import Heading, load_maze, maze_names, neighbour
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


def test_a_speed_run_that_goes_in_circles_is_an_error():
    def next_heading(known, cell, heading, targets):
        if mission.phase != Phase.SPEED_RUN:
            return flood_fill.next_heading(known, cell, heading, targets)
        return Heading.E if cell == (0, 0) else Heading.W

    mission = corridor(stand_in(next_heading, 'circler'))
    for _ in range(4):
        drive(mission)
    with pytest.raises(AlgorithmError, match='"circler".*3 steps'):
        mission.next_move()


def test_no_way_in_the_speed_run_ends_the_run():
    def next_heading(known, cell, heading, targets):
        if mission.phase == Phase.SPEED_RUN:
            return None
        return flood_fill.next_heading(known, cell, heading, targets)

    mission = corridor(stand_in(next_heading))
    for _ in range(4):
        drive(mission)
    assert mission.next_move() is None
    assert mission.phase == Phase.NO_ROUTE and mission.speed_path == []


def test_a_speed_move_that_ends_short_of_the_goal_is_stuck():
    mission = corridor()
    for _ in range(4):
        drive(mission)
    mission.next_move()
    mission.arrived((1, 0), Heading.E)
    assert mission.next_move() is None
    assert mission.phase == Phase.STUCK


@pytest.mark.parametrize('name', maze_names())
def test_flood_fill_finishes_every_maze_on_a_shortest_path(name):
    maze = load_maze(name)
    mission = solve(maze, flood_fill)
    assert mission.phase == Phase.FINISHED and mission.cell in maze.goals

    # Breadth-first search over what the mouse knows, independent of flood_fill.
    known = mission.known.known_only()
    frontier, seen, steps = [maze.start], {maze.start}, 0
    while not set(frontier) & maze.goals:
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
    while True:
        mission.sense({side: Wall.WALL if maze.has_wall(mission.cell, side) else Wall.OPEN
                       for side in Heading})
        move = mission.next_move()
        if move is None:
            break
        cell = mission.cell
        for _ in range(move.cells):
            cell = neighbour(cell, move.heading)
        mission.arrived(cell, move.heading)
    assert mission.phase == Phase.FINISHED
    assert phases == {Phase.SEARCH, Phase.RETURN, Phase.SPEED_RUN}
