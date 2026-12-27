# T-010 `navigator`, `referee`, RViz and the end-to-end test: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ros2 launch micromouse_bringup sim.launch.py` makes the classic mouse search the maze, return, do a speed run, and prints the result, with the discovered maze visible in RViz.

**Architecture:** `navigator` runs the existing `Mission`: walls in, `Move` goals out. It publishes what it knows as `/known_maze` and, for RViz, as markers built by the pure function in `markers.py`. `referee` alone reads the true pose; `RunClock` in it is plain Python. The launch file computes the start facts.

**Tech Stack:** ROS 2 Lyrical, `rclpy`, `rosidl`, `visualization_msgs`, Gazebo 10, RViz, pytest, launch_testing.

**Spec:** [[2026-12-26-labrat-design]], Task 10 of [[2026-12-26-labrat-v01-plan]]. Where this plan differs from Task 10 it says so with **[call]**.

## Global Constraints

- `micromouse_core` never imports `rclpy`. Only `referee` subscribes to `/ground_truth`. `navigator` and `motion` never get a maze name or path; `navigator` learns the maze size, the start cell and heading and the goal cells, nothing else about the maze.
- Nothing `referee` publishes affects driving.
- All nodes use simulated time (`use_sim_time`), and every time limit here is in simulated seconds.
- Cells are `(x, y)`, x east, y north; the centre of a cell is `((x + 0.5) * cell_size, (y + 0.5) * cell_size)`; metres, radians, seconds. The cell size comes from the robot file.
- Every dependency is in `package.xml`. Copy the style of `motion.py`: parameters without defaults, short methods, one thread, no waiting in callbacks.
- Style: `ament_flake8`, 99 columns, single quotes, plain names, short functions, a comment where the reason is not obvious.
- Tests that start ROS nodes set their own `ROS_DOMAIN_ID` (101 is `test_motion.py`, 1 to 100 are the Gazebo tests, so use 102 and 103). colcon runs packages in parallel. Tests that start Gazebo live in `micromouse_bringup/test` and use `gazebo_processes.py`. Every wait has a limit.
- Run `colcon` from `~/ros2_ws` with `--base-paths src/LabRat`, one build at a time.
- Every new check is shown failing once against a deliberate break, then restored.

## Review Focus

1. A `/walls` message from an earlier cell must not be taken for the new cell (Task 2).
2. An algorithm that raises or answers nonsense: the node ends with an error naming the algorithm and the launch ends, no endless loop (Task 2, 3).
3. The mouse believes it is at the goal but truly is not, in the search or only in the speed run: `LOST`, not success (Task 1).
4. The run times out while a move is under way: one result is printed, and the late result of that move starts nothing (Task 2).
5. A maze with several goal cells or one that is not square: all goal cells reach `navigator` and `referee`, and rows and columns are not swapped in the message (Task 1, 2, 3).

---

### Task 1: Messages, markers and the referee

**Files:**
- Create: `micromouse_msgs/msg/{KnownMaze,RunResult}.msg`, `micromouse_control/micromouse_control/{markers,referee,spin}.py`, `micromouse_control/test/{test_markers,test_referee}.py`
- Modify: `micromouse_msgs/CMakeLists.txt`, `micromouse_control/{setup.py,package.xml}`, `micromouse_control/micromouse_control/motion.py` (only `main`)

**Interfaces (produces):**
- `KnownMaze.msg`: `std_msgs/Header header`, `uint8 width`, `uint8 height`, `uint8[] walls` (4 per cell, index `Heading`, values of `Wall`; cells row by row from `(0, 0)`: `(0,0), (1,0), ...`), `int32[] values` (same order, -1 = none), `uint8[] path_x`, `uint8[] path_y`, `string phase` (a name of `micromouse_core.mission.Phase`). Comments in the file say this.
- `RunResult.msg`: `string maze, string robot, string algorithm, string outcome, float64 search_time, float64 speed_run_time` (seconds, -1 = not done), `uint32 cells_visited, uint32 path_length` (moves from cell to cell, 0 if the outcome is not `FINISHED`).
- `markers.maze_markers(message: KnownMaze, cell_size: float) -> MarkerArray`, frame `map`, the header stamp of the message.
- `spin.spin(node_class)`: the body of today's `motion.main` for any node class. `motion.main` becomes `spin(Motion)`; the comments move along. An exception of a node other than the ones handled there still gets out, so the process ends with a traceback and a non-zero code.
- `referee.RunClock(start: Cell, goals: set[Cell])` with `update(time: float, cell: Cell)` and attributes `search_time: float | None`, `speed_run_time: float | None`, `visited: set[Cell]`.
- Executable `referee`. Parameters without defaults: `maze, robot, algorithm` (string), `start_x, start_y` (int), `goal_x, goal_y` (integer arrays), `cell_size` (float). Subscribes to `/ground_truth` (`Odometry`) and `/known_maze` (reliable, transient local); publishes `/run_result` (reliable, transient local, depth 1) once.

**Decisions [call]:**
- Markers, in this order: a `DELETEALL`; namespace `grid`, one thin grey `LINE_LIST` with all cell borders; `walls`, one `LINE_LIST` with each known wall once (two points per wall; walls that are `OPEN` or `UNKNOWN` are not drawn); `path`, one `LINE_STRIP` through the cell centres, left out below two cells; `values`, one `TEXT_VIEW_FACING` per value that is not -1, in the middle of the cell. The grid is a marker because an RViz Grid has a fixed cell size and place, and ours depend on robot and maze.
- `RunClock`: search time runs from first leaving the start cell to first entering a goal. After that, every time the start cell is left the clock starts again, and the first goal entered then sets `speed_run_time`. Later updates change neither.
- The time comes from the stamps of `/ground_truth`, the cell from `floor(position / cell_size)`.
- The run is over when the phase in `/known_maze` is not one of `SEARCH, RETURN, SPEED_RUN` (use `RUNNING` of `mission.py`). The outcome is that phase, except that `FINISHED` becomes `LOST` when the time that proves it is missing: `speed_run_time` if a message with phase `SPEED_RUN` was seen, else `search_time`. The subscription keeps 10 messages so that this phase is not skipped.
- `cells_visited` is the size of `RunClock.visited`, so it is the true number. `path_length` is the number of cells in the message's path minus 1.
- The result is printed as two or three plain log lines with units, `-` for a time that is missing, and published.

- [ ] **Step 1: Failing tests.** `test_referee.py`, plain part:

```python
def clock_after(*updates):
    clock = RunClock((0, 0), {(2, 0), (2, 1)})
    for time, cell in updates:
        clock.update(time, cell)
    return clock

def test_both_times():
    clock = clock_after((0.0, (0, 0)), (5.0, (0, 0)), (6.0, (1, 0)), (8.0, (2, 0)),
                        (9.0, (1, 0)), (10.0, (0, 0)), (12.0, (1, 0)), (12.5, (2, 1)))
    assert clock.search_time == pytest.approx(2.0)
    assert clock.speed_run_time == pytest.approx(0.5)
    assert clock.visited == {(0, 0), (1, 0), (2, 0), (2, 1)}
```

  Also: back through the start before the goal still counts the search from the first departure; never entering a goal leaves both `None`; standing in the goal or wandering in and out of it without going back to the start leaves `speed_run_time` `None`.
  Node part (domain 102, node in process on one executor, fake publishers): a good run with a speed run gives one `/run_result` with `FINISHED`, both times, cells and path length; `FINISHED` with the truth never in the goal gives `LOST` and path length 0; a true search but a speed run that truly ends beside the goal gives `LOST`; `FINISHED` without a `SPEED_RUN` phase needs only the search time and reports speed run time -1; `TIMEOUT` is passed on; a second final message publishes nothing more.
  `test_markers.py`: for a 3x2 message with the outer walls and one inner wall, seen from both sides, the `walls` marker has `2 * 11` points and contains the inner wall's end points; a value of -1 has no text; the text of cell `(2, 1)` is at `(2.5, 1.5) * cell_size`; a path of one cell gives no `path` marker; the first marker is `DELETEALL`.
- [ ] **Step 2:** Run them, they fail on the import.
- [ ] **Step 3:** Implement. Package tests of `micromouse_control` exit 0, `test_motion.py` included.
- [ ] **Step 4:** Show failing once: `LOST` with the check removed, the `values` text with x and y swapped, `RunClock` without the "back at the start" condition.
- [ ] **Step 5:** Commit `feat: add the known maze and run result messages`, `feat: add the maze markers`, `feat: add the referee`.

### Task 2: The `navigator` node

**Files:**
- Create: `micromouse_control/micromouse_control/navigator.py`, `micromouse_control/test/test_navigator.py`
- Modify: `micromouse_core/micromouse_core/mission.py`, `micromouse_core/test/test_mission.py`, `micromouse_control/{setup.py,package.xml}`

**Interfaces:**
- Consumes: `KnownMaze.msg`, `maze_markers`, `spin` (Task 1); `Mission`, `load_algorithm`, `/move`, `/walls`.
- Produces: `Mission.cell_values() -> dict[Cell, int]` in the core. Executable `navigator`. Parameters without defaults: `width, height, start_x, start_y, start_heading` (int), `goal_x, goal_y` (integer arrays), `algorithm` (string), `cell_size, time_limit` (float). Publishes `/known_maze` and `/known_maze_markers`, both reliable, transient local, depth 1.

**Decisions [call]:**
- `Mission.cell_values()` returns the numbers the algorithm uses in the present phase: towards the start in `RETURN`, otherwise towards the goals; on the known walls only (`known_only()`) from `SPEED_RUN` on, otherwise on the known maze. An algorithm without `cell_values` gives `{}`; one that raises gives an `AlgorithmError` naming it, like `next_heading`. Share the choice of targets with `next_move`.
- One method decides what happens next, and `/walls`, the action result and a 0.1 s timer on the node's clock all call it. States: waiting for the start, a move is under way, over.
  - **Start:** when `/walls` for the start cell is there and the action server is ready, sense and send the first move. There is no 3 s limit here, unlike Task 10: Gazebo may take that long to put the mouse in, and `motion` already names a silent sensor. The time limit covers it.
  - **A move is done** when both the result and a `/walls` message for the reached cell are there. The stored `/walls` message is dropped when a goal is sent, so an old one is never used; one for another cell is ignored. Then `arrived`, `sense`, `next_move`.
  - If one of the two is there and the other does not come within 3 s, or the goal is rejected, or the move fails, the run ends as `STUCK` with a logged error that says which.
- The time limit counts from the first tick of the simulated clock. It ends the run as `TIMEOUT`; no further goal is sent. The mouse finishes its present move and stops by itself. A result that comes after the end is ignored.
- After every step and at the end, `/known_maze` and the markers are published once, in this order: `mission.stop` or `next_move` first, then publish, then send the goal, so the final phase is always published. The path is `speed_path` if there is one, else `search_path`. The stamp is the node's clock.
- Each contradiction from `sense()` logs a warning with cell and side. Each change of phase logs one info line.
- An `AlgorithmError` is not caught: the traceback shows the author the line in their algorithm. The node ends with a non-zero code. The mouse stands still then, because the algorithm is only asked between moves.

- [ ] **Step 1: Failing tests** for `Mission.cell_values()` in `test_mission.py` with the corridor: towards the goal at first, `{(0,0): 0, (1,0): 1, (2,0): 2}` in `RETURN`; in the speed run a cell behind an unknown wall has no value; `{}` for an algorithm without the function; an `AlgorithmError` with the name for one that raises. Implement, pass, commit `feat: let the mission report the cell values`.
- [ ] **Step 2: Failing node tests** in `test_navigator.py` (domain 103), with a fake `motion` in the test: an action server `/move` and a `/walls` publisher (transient local) that answer from a real maze given as text, a settable order and delay, and a `/clock` publisher the test controls. Mazes: a 3x2 one that needs a turn and has two goal cells, and a corridor. Tests:
  - A full run with `flood_fill` ends `FINISHED`; the last `/known_maze` has width 3, height 2, the walls of the visited cells in the documented order, and the path; at least one goal in the speed run was `fast` and the earlier ones were not.
  - `/walls` after the result, and before it, both work and use the new walls. An old `/walls` message for the previous cell, sent again after the goal, is not used.
  - A result without `/walls`: `STUCK` after 3 simulated seconds, not after 2; an error is logged. The same for `/walls` without a result, for a failed move and for a rejected goal.
  - A wall that contradicts an earlier reading logs a warning.
  - `time_limit` reached during a move: `TIMEOUT` is published; the result that comes later sends no new goal.
  - `wall_follower` ends `FINISHED` at the goal without a fast move, and all values are -1.
  - No goal is sent before `/walls`.
  - A broken algorithm (patch `load_algorithm`): the exception with its name gets out of the executor's `spin`.
  - Ctrl+C on the process ends it without a traceback (as in `test_motion.py`).
- [ ] **Step 3:** Implement `navigator.py`. Package tests exit 0 three times in a row.
- [ ] **Step 4:** Show failing once each: the old `/walls` message, the 3 s limit, the time limit, the contradiction warning, with that part disabled.
- [ ] **Step 5:** Commit `feat: add the navigator node`.

### Task 3: Launch, RViz and the end-to-end test

**Files:**
- Create: `micromouse_bringup/config/sim.rviz`, `micromouse_bringup/test/test_end_to_end.py`
- Modify: `micromouse_bringup/micromouse_bringup/options.py`, `micromouse_bringup/launch/sim.launch.py`, `micromouse_bringup/{setup.py,package.xml}`, `micromouse_bringup/test/{test_options,test_launch}.py`, `docs/plan/Project Plan.md` (code map)

**Interfaces:**
- Consumes: the executables `navigator` and `referee` and their parameters.
- Produces: `navigator_parameters(maze_name, robot_name, algorithm) -> dict` and `referee_parameters(maze_name, robot_name, algorithm) -> dict` in `options.py`, both with `use_sim_time` true; `time_limit` is 600.0.

**Decisions [call]:**
- The launch starts all three nodes. If one of them ends, the whole launch ends with a reason that names it, like the Gazebo server today: a run without it cannot go on. After a normal run all nodes stay up, so the windows stay open until Ctrl+C.
- RViz: fixed frame `map`, `MarkerArray` on `/known_maze_markers` (transient local), `RobotModel` from `/robot_description`, seen from above, the 8x8 classic maze filling the view, frame rate 10. No Grid display (Task 1 draws the grid).

- [ ] **Step 1: Failing tests.** `test_options.py`: the two dictionaries for `tiny`, `classic`, `flood_fill`; with a maze of several goal cells all of them are there; no value for `navigator` or `motion` contains the maze name or a `.txt` path. `test_launch.py`: killing `navigator` ends the launch and leaves nothing behind; RViz is started with the installed `sim.rviz`.
- [ ] **Step 2: Failing end-to-end test** (`launch_testing`, `sim.launch.py` with `tiny`, no windows): `/run_result` within 180 s has outcome `FINISHED`, both times above zero, the speed run faster than the search; `cells_visited` and `path_length` equal those of `solve(load_maze('tiny'), flood_fill)`, the run on a perfect grid. Only `referee` subscribes to `/ground_truth`. The parameters of the running `navigator` and `motion`, read over their parameter services, contain no maze name or path. After shutdown no process of the test's `GZ_PARTITION` is left.
- [ ] **Step 3:** Implement the launch changes and the RViz file. The tests pass. `rviz2 -d` on the file starts without an error about a display or the frame.
- [ ] **Step 4:** Show the end-to-end test failing with `fast_speed: 0.0`, restore. Run it 5 times in a row; all pass; quote the times.
- [ ] **Step 5: `simple`, headless**, with `flood_fill` and with `wall_follower`, 3 runs each: quote outcome and times. **`simple` has a straight of 4 cells that may end about 20 mm off:** report how far the true pose is from the cell centre after each move of one run (a throwaway script, not committed) and any contradicting wall. If a run fails or the error passes 30 mm, stop and report; do not tune.
- [ ] **Step 6:** `island` with `wall_follower`, headless, ends `TIMEOUT` (10 minutes, in the background).
- [ ] **Step 7:** Measure the simulation speed on `simple` with both windows (`GALLIUM_DRIVER=d3d12` set), and with RViz alone, from `/clock` against real time, over 20 s each. Before: 0.55 to 0.65 with both. Report only.
- [ ] **Step 8:** Code map in `Project Plan.md`: the run is complete. Commit `feat: run the whole mission from the launch file`, `test: add the end-to-end run`.
