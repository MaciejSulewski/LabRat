# LabRat v0.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command shows a micromouse exploring an unknown maze in Gazebo, returning, and doing a faster run.

**Architecture:** All decisions live in `micromouse_core`, plain Python: a `Mission` state machine drives any algorithm and is used both by the offline runner and by the ROS `navigator`. `motion` turns `Move` goals into wheel commands; `referee` alone reads the true pose. The world is generated from a maze file at launch.

**Tech Stack:** ROS 2 Lyrical, Gazebo 10 (`ros_gz`), Python 3.14, xacro, colcon, pytest, launch_testing.

**Spec:** [[2026-12-26-labrat-design]], amended by [[ADR-002 CPU lidar]].

Each task below is one ledger task, one branch and one PR. Commit after each step group (tests + code) with Conventional Commits. "Run the package tests" means, from `~/ros2_ws`: `colcon build --packages-up-to <pkg> && source install/setup.bash && colcon test --packages-select <pkg> --return-code-on-test-failure`, expected exit 0. Every task ends with `python3 scripts/verify.py`, expected `verify: ok`.

## Global Constraints

- `micromouse_core` never imports `rclpy`. Algorithms never see the true maze, sensors or metres. Only `referee` subscribes to `/ground_truth`.
- `micromouse_msgs` is `ament_cmake`; the other packages are `ament_python`. Every dependency is in `package.xml`, so `rosdep` can install it in CI.
- All nodes use simulation time. Every time limit is in simulated seconds, except the "no sensor data" check, which uses a steady clock because the simulated clock may be what is missing.
- Cells are `(x, y)`, x to the east, y to the north, `(0, 0)` the south-west corner. The centre of a cell in the world is `((x + 0.5) * cell_size, (y + 0.5) * cell_size)`; yaw 0 is east. Metres and radians everywhere.
- Cell size and all robot sizes come from the robot's parameter file, never from code.
- Physics: DART with the `bullet` collision detector, 2 ms step. All walls in one static link, each wall `cell_size + wall_thickness` long so that corners close; no free-standing posts **[call]**.
- Every `ament_python` package declares `extras_require={'test': ['pytest']}` in `setup.py`; without it colcon can skip its tests and still succeed.
- Style: `ament_flake8`, 99 columns, single quotes. Plain names, short functions.
- All tests that start Gazebo live in `micromouse_bringup/test`, so they run one after another. They get their own `GZ_PARTITION` and `ROS_DOMAIN_ID` and a time limit.

## Review Focus

1. A maze file saved with CRLF, trailing blank lines, or not square: loads normally (T-005).
2. An algorithm that returns a heading into a known wall, or raises: the run ends with an error naming the algorithm, no endless loop (T-007).
3. Ctrl+C on the launch: no `gz` process stays behind (T-008).
4. A simulation slower than real time: no false `STUCK` or `TIMEOUT` (T-009).
5. A robot that believes it is at the goal but truly is not: reported as `LOST`, not as success (T-010).

---

### Task 5: T-005, `micromouse_core` maze model, and the colcon gates

**Files:**
- Create: `micromouse_core/{package.xml,setup.py,setup.cfg,resource/micromouse_core}`, `micromouse_core/micromouse_core/{__init__,maze}.py`, `micromouse_core/mazes/{tiny,simple,island}.txt`, `micromouse_core/test/test_maze.py`
- Modify: `scripts/verify.py`, `.github/workflows/ci.yml`

**Interfaces (produces):**
- `Heading(IntEnum)`: `N=0, E=1, S=2, W=3`; methods `left()`, `right()`, `opposite()`.
- `Cell = tuple[int, int]`; `neighbour(cell: Cell, heading: Heading) -> Cell`.
- `Maze` (frozen dataclass): `width: int`, `height: int`, `start: Cell`, `start_heading: Heading`, `goals: frozenset[Cell]`; methods `has_wall(cell, heading) -> bool`, `walls() -> list[tuple[Cell, Heading]]` (each physical wall once).
- `MazeError(ValueError)`, `parse_maze(text: str) -> Maze`, `load_maze(name: str) -> Maze`, `maze_names() -> list[str]`. Maze files are installed to `share/micromouse_core/mazes`.

**Format:** first line is the north edge. Edge lines are `o` followed by `---` or three spaces per cell, ending in `o`. Cell lines hold `|` or a space on each cell border and `S`, `G` or a space in the middle of each cell.

- [ ] **Step 1: Failing tests** in `test_maze.py`:

```python
SMALL = 'o---o---o\n| G     |\no---o   o\n| S     |\no---o---o\n'

def test_reads_cells_and_walls():
    maze = parse_maze(SMALL)
    assert (maze.width, maze.height) == (2, 2)
    assert maze.start == (0, 0) and maze.start_heading == Heading.E
    assert maze.goals == {(0, 1)}
    assert maze.has_wall((0, 0), Heading.N) and maze.has_wall((0, 1), Heading.S)
    assert not maze.has_wall((1, 0), Heading.N)
    assert len(maze.walls()) == 9
```

  Also: `parse_maze(SMALL.replace('\n', '\r\n') + '\n\n') == parse_maze(SMALL)`; a 3x2 maze parses with `width == 3, height == 2`; `load_maze('nope')` raises `MazeError` whose text lists `tiny`, `simple` and `island`. Parametrized broken files raise `MazeError` matching `line N`: uneven row, hole in the outer wall, bad character, second `S`, start not in a corner, start with two exits. Without a line number: no start, no goal, goals not connected, goal unreachable. For the shipped mazes: sizes 4x4, 8x8, 8x8, and all load.
- [ ] **Step 2:** `python3 -m pytest micromouse_core/test` fails on the import.
- [ ] **Step 3:** Implement `maze.py` and draw the three mazes. In `tiny` the start has at least three open cells in a row ahead of it (T-008 drives there). `simple` must be solvable by a left-hand wall follower; in `island` the goal must stand on a block of walls not connected to the outer wall, so a wall follower circles forever. T-007 proves both.
- [ ] **Step 4:** Package tests pass.
- [ ] **Step 5: Gates.** `verify.py` first runs `build` (`colcon build`), then `colcon-test` (`colcon test --return-code-on-test-failure`) together with the existing gates; a failed build skips `colcon-test` and is reported as a failure. `colcon-test` also fails when an `ament_python` package with a `test/` folder has no `pytest.xml` from this run with at least one test. The colcon bases are in the workspace root when the repository's parent folder is `src`, otherwise in the repository (as in CI); `--base-paths` is the repository only. `lint` also covers every folder holding a `package.xml`. In CI: `rosdep update && rosdep install --from-paths . --ignore-src -y` replaces the package list where possible, `timeout-minutes: 30`.
- [ ] **Step 6:** Show each new gate failing once: a syntax error in `setup.py` (build), a wrong assertion (colcon-test), `extras_require` removed (colcon-test, missing results). Restore, `verify: ok`.

### Task 7: T-007, Algorithms, mission and offline runner

**Files:**
- Create: `micromouse_core/micromouse_core/{known_maze,mission,solve}.py`, `micromouse_core/micromouse_core/algorithms/{__init__,flood_fill,wall_follower}.py`, tests `test_known_maze.py`, `test_algorithms.py`, `test_mission.py`, `test_solve.py`
- Modify: `micromouse_core/setup.py` (entry point `solve`)

**Interfaces:**
- Consumes: everything T-005 produces.
- `Wall(IntEnum)`: `UNKNOWN=0, OPEN=1, WALL=2`. `KnownMaze(width, height)`: outer walls known from the start; `get(cell, heading) -> Wall`; `set(cell, heading, wall) -> bool` (updates both sides, newer reading wins, returns True if it contradicts an earlier one); `known_only() -> KnownMaze` (a copy with every unknown wall turned into a wall).
- An algorithm is a module in `algorithms/` with `next_heading(known: KnownMaze, cell: Cell, heading: Heading, targets: set[Cell]) -> Heading | None`. Optional: `cell_values(known, targets) -> dict[Cell, int]`, and `KEEPS_MAP = False` for one whose run ends at the goal **[call]**. `load_algorithm(name)`, `algorithm_names()`; an unknown name raises `ValueError` listing the valid ones.
- `Move` (frozen dataclass): `heading: Heading`, `cells: int`, `fast: bool`. `Phase(Enum)`: `SEARCH, RETURN, SPEED_RUN, FINISHED, NO_ROUTE, STUCK, TIMEOUT`.
- `Mission(algorithm, width, height, start, start_heading, goals)`: `sense(walls: dict[Heading, Wall]) -> list[Heading]` (contradictions), `next_move() -> Move | None` (None when the run is over), `arrived(cell, heading)`, `stop(phase)`; attributes `known, phase, cell, heading, visited: set[Cell], speed_path: list[Cell]`. `AlgorithmError(RuntimeError)`.
- `solve(maze: Maze, algorithm) -> Mission` runs it on a perfect grid.

**Decisions:** search and return move one cell at a time. The speed run calls the same algorithm on `known.known_only()` and joins equal headings into one `Move(fast=True)`. It is planned again before every move, from the cell really reached, so `speed_path` holds the cells driven; a plan over `width * height` steps ends with `TIMEOUT` (changed after the review). `Mission` has no limit on repeated wrong arrivals: that is the navigator's time limit. Flood fill recomputes distances on every call and prefers going straight on ties, then left, right, back. The wall follower looks only at the current cell: left, straight, right, back.

- [ ] **Step 1: Failing tests.** Known maze: both sides updated; outer walls known; contradiction returned. Algorithms: flood fill values on a hand-made 3x3 known maze, written out as numbers; walled-in cell gives `None`. Mission: `flood_fill` ends `FINISHED` on all three mazes; `wall_follower` ends `FINISHED` at a goal cell on `tiny` and `simple` with no speed run, and `TIMEOUT` on `island`; flood fill's `speed_path` length equals a breadth-first search, written in the test, over `known.known_only()`; an algorithm returning a heading into a known wall, and one that raises, both give `AlgorithmError` with the algorithm's name; a spy algorithm checks that on every search and return call each wall is `UNKNOWN` unless it is an outer wall or belongs to a visited cell, and that on speed run calls each such wall is `WALL`, never `OPEN`.
- [ ] **Step 2:** Tests fail on the import.
- [ ] **Step 3:** Implement. `solve` ends a phase after `4 * width * height` moves with `TIMEOUT`: a wall follower that has been in every cell with every heading can only repeat itself.
- [ ] **Step 4: Command line.** `solve --maze NAME --algorithm NAME` prints the maze in the file format with the path as `*`, then search moves, cells visited, path length. `--all` prints one row per maze and algorithm, "did not finish" for a `TIMEOUT`. Unknown names exit 2 and list the valid ones. Test both through `main(argv)` with `capsys`.
- [ ] **Step 5:** Package tests pass; `ros2 run micromouse_core solve --all` shows 6 rows, only `island` with `wall_follower` "did not finish".

### Task 8: T-008, World, classic robot and launch

**Files:**
- Create: `micromouse_description/` (`urdf/micromouse.urdf.xacro`, `config/classic.yaml`), `micromouse_gazebo/` (`micromouse_gazebo/world.py`, `config/bridge.yaml`, `test/test_world.py`), `micromouse_bringup/` (`launch/{gazebo,sim}.launch.py`, `micromouse_bringup/options.py`, `test/test_options.py`, `test/test_sim_smoke.py`)
- Modify: `docs/sources.md`

**Interfaces:**
- Consumes: `Maze.walls()`, `load_maze`, `maze_names`, `algorithm_names`.
- `build_world(maze: Maze, robot: dict) -> str` (SDF). `robot` is the `robot:` part of the robot file.
- `config/<robot>.yaml`: `robot:` with `cell_size, wall_thickness, wall_height, body_length, body_width, wheel_radius, wheel_radius_error, lidar_x, lidar_noise, gyro_noise`, and `motion:` with the parameters of T-009. Classic: 0.18, 0.012, 0.05, 0.10, 0.08. The wheel separation is `body_width - 2 * wheel_radius`, computed in the xacro (changed after the review).
- `gazebo.launch.py`: world, robot, bridge and `robot_state_publisher`, nothing that drives. `sim.launch.py` includes it and adds the rest. Tests start `gazebo.launch.py` plus only the nodes they need, so later nodes do not compete for `/cmd_vel` or `/move`.
- `check_options(maze, robot, algorithm) -> None`, raises `ValueError` listing the valid names.
- Topics: `/scan` (5 beams, -90 to +90 degrees, 50 Hz), `/imu` (100 Hz), `/odom` (wheels), `/cmd_vel`, `/ground_truth` (Gazebo's odometry publisher, world frame), `/joint_states` (wheels, from Gazebo's joint state publisher), `/clock`.

**Decisions [call]:** the IMU publishes no orientation (`enable_orientation` false), because Gazebo's would be the true heading; `motion` integrates the noisy turn rate. The wheel error is the diff-drive plugin's `wheel_radius`, set to the real radius times `1 + wheel_radius_error` (0.02). The Gazebo server and window are separate processes, so `gui:=false` drops only the window. `QT_QPA_PLATFORM=xcb` is set for the RViz process only, and only when `WAYLAND_DISPLAY` is set.

- [ ] **Step 1: Failing world tests:** for `tiny` with cell sizes 0.18 and 0.09, the number of collisions in the `maze` link equals `len(maze.walls())`; the wall north of `(0, 0)` is centred at `(cell/2, cell)`; all walls sit in one link; the collision detector is `bullet`. The expanded xacro contains the `lidar_noise` and `gyro_noise` values of `classic.yaml`, both above zero. Options: each unknown name raises and lists the valid ones.
- [ ] **Step 2:** Implement `world.py`, the xacro, the bridge file, `options.py`. Check contest cell and wall sizes against public rules and add the rows to `docs/sources.md`.
- [ ] **Step 3: Launch** with `maze` (`simple`), `robot` (`classic`), `algorithm` (`flood_fill`), `gui` (true), `rviz` (true), `seed` (1, passed to `gz sim --seed`; check that the same seed repeats the noise, and drop the option if it does not; it did not, so there is no `seed`). The world goes to a temporary file. A dead server ends the launch.
- [ ] **Step 4: Smoke test** (`launch_testing`, `gazebo.launch.py`, `tiny`, no window): within 60 s `/scan` has 5 ranges with the side beams within 20 mm of `(cell_size - wall_thickness) / 2`; after about 0.3 m of driving forward, the distance on `/odom` divided by the distance on `/ground_truth`, each from its own first sample and at equal time stamps, shows the wheel error (above 1.01; shown failing with `wheel_radius_error` 0, and the bound adjusted if slip alone reaches it); after shutdown no process with the test's `GZ_PARTITION` in `/proc/*/environ` is left.
- [ ] **Step 5:** Run with both windows; write the speed into the session note. If below 0.9, spend at most one hour on it (sensor rate, broadcaster rate, step), then leave it documented.

### Task 9: T-009, Messages and the `motion` node

**Files:**
- Create: `micromouse_msgs/` (`action/Move.action`, `msg/Walls.msg`), `micromouse_control/` (`micromouse_control/{sensing,motion}.py`, `test/{test_sensing,test_motion}.py`), `micromouse_bringup/test/test_driving.py`
- Modify: `micromouse_description/config/classic.yaml` (`motion:`), `micromouse_bringup/launch/sim.launch.py`

**Interfaces:**
- `Move.action`: goal `uint8 heading` (values of `Heading`), `uint8 cells`, `bool fast`; result `bool success`, `uint8 x`, `uint8 y`; feedback `uint8 x`, `uint8 y`. The robot first turns to `heading`, then drives `cells` cells; 0 cells is a turn only. `Walls.msg`: `std_msgs/Header header`, `uint8 x`, `uint8 y`, `uint8[4] walls` (index `Heading`, values of `Wall`).
- `motion` serves `/move`, publishes `/walls` (reliable, transient local) once at the start and at the end of each move, before the result, and the transform `map` to `base_link` from its own estimate. Parameters: `start_x, start_y, start_heading`, sizes from the robot file, `search_speed, fast_speed, acceleration, turn_speed`, gains, `stuck_time` (3.0).
- Pure functions in `sensing.py`: `walls_from_scan(ranges, heading, cell_size, wall_thickness, lidar_x) -> dict[Heading, Wall]` (the side behind stays `UNKNOWN`); `side_offset(ranges, cell_size, wall_thickness) -> float | None` (metres left of centre, None without a side wall); `front_error(ranges, cell_size, wall_thickness, lidar_x) -> float | None`; `speed_at(distance_done, distance_total, top_speed, acceleration) -> float`.

**Decisions [call]:** the robot turns on the spot and stops at the end of every move. A beam counts as a wall when it is shorter than the distance to a wall of this cell plus half a cell. Infinite readings mean no wall.

- [ ] **Step 1: Failing tests** for the pure functions, with ranges worked out by hand for a centred classic robot: walls on both sides and front; open front (`inf`); 10 mm left of centre gives `side_offset` 0.010; one side wall only; heading `S` maps left to `E`; speed zero at both ends and never above the top speed.
- [ ] **Step 2:** Implement `sensing.py`; tests pass.
- [ ] **Step 3: Failing node tests** with fake `/scan`, `/imu`, `/odom` and `/clock`: odometry that stands still fails the move after 3 simulated seconds with zero `/cmd_vel`; the same with the clock at a tenth of real speed does not fail early; no `/scan` for 5 real seconds logs an error naming `/scan` (this also covers a robot that Gazebo refused to create: `create` still exits 0).
- [ ] **Step 4:** Implement `motion.py`: control on each scan, one thread, the action callback awaits a future (changed in [[2026-12-26-t-009-motion-plan]]), no sleeping in callbacks.
- [ ] **Step 5: In Gazebo**, `tiny`, headless: drive its flood fill route by hand-written `Move` goals; the true pose is within 15 mm and 5 degrees of the cell centre after each. Keep it as `test_driving.py` (`gazebo.launch.py` plus `motion`).

### Task 10: T-010, `navigator`, `referee`, RViz and the end-to-end test

**Files:**
- Create: `micromouse_msgs/msg/{KnownMaze,RunResult}.msg`, `micromouse_control/micromouse_control/{navigator,referee,markers}.py`, `micromouse_bringup/config/sim.rviz`, tests `test_navigator.py`, `test_referee.py`, `test_markers.py`, `micromouse_bringup/test/test_end_to_end.py`
- Modify: `micromouse_bringup/launch/sim.launch.py`

**Interfaces:**
- Consumes: `Mission`, `/move`, `/walls`.
- `KnownMaze.msg`: `header, uint8 width, uint8 height, uint8[] walls` (4 per cell, row by row from `(0, 0)`), `int32[] values` (-1 = none), `uint8[] path_x, uint8[] path_y, string phase`. `RunResult.msg`: `string maze, string robot, string algorithm, string outcome, float64 search_time, float64 speed_run_time` (-1 = not done), `uint32 cells_visited, uint32 path_length`.
- `navigator` parameters: `width, height, start_x, start_y, start_heading, goal_x[], goal_y[], algorithm, time_limit` (600 s). It publishes `/known_maze` (transient local) and `/known_maze_markers`.
- `RunClock(start, goals)` in `referee.py`, plain Python: `update(time: float, cell: Cell)`; attributes `search_time, speed_run_time`.

**Decisions [call]:** `navigator` owns the time limit, so nothing the referee publishes affects driving. When the navigator's phase says the run is over, the referee prints the result; if the phase is `FINISHED` but the true pose never entered the goal in a run, the outcome is `LOST`. The two topics may arrive in any order, so `navigator` calls `Mission.sense()` only when it has both the `Move` result and a `Walls` message for the reached cell that is newer than the goal it sent; the first `sense()` needs only the `Walls` message for the start cell; if either takes more than 3 simulated seconds the run ends `STUCK` with an error. It logs a warning for each contradiction `sense()` returns. The launch computes the start facts from the maze and passes only those to `navigator`.

**From T-009:** send the first goal only after `/walls` has arrived; one sent right after the server appeared got lost. After a failed move the estimated cell cannot be trusted, so the run ends. Decide what the launch does when `motion` dies. Start the end-to-end test from `sim.launch.py`, because no other test checks that it starts `motion`. Straights that end without a wall ahead add up to 5 mm per cell, and `simple` has one of 4 cells: check that the mouse still turns freely there.

- [ ] **Step 1: Failing tests.** `RunClock`: from a list of `(time, cell)`, search time runs from first leaving the start to entering a goal, speed run time from leaving the start again; a run that never enters the goal leaves both None. Markers: one line per known wall, one text per cell value. Navigator, with a fake `/move` server: the result arriving before `/walls` still uses the new walls; missing `/walls` ends `STUCK`; a contradicting wall logs a warning.
- [ ] **Step 2:** Implement the three modules and the RViz configuration (grid, markers, robot, `map` frame) with a low frame rate: on this machine the simulation runs at 0.91 of real time with the Gazebo window alone, 1.00 with RViz alone and 0.55 to 0.65 with both. Measure again with 10 frames per second.
- [ ] **Step 3: End-to-end test:** headless `tiny`, `classic`, `flood_fill`; `/run_result` within 180 s has outcome `FINISHED` and both times above zero; only `referee` subscribes to `/ground_truth` (`get_subscriptions_info_by_topic`); no parameter of `navigator` or `motion` contains a maze name or path.
- [ ] **Step 4:** Show it failing with `fast_speed` 0, restore. Run it 5 times in a row; all pass.
- [ ] **Step 5:** `simple` with windows for both algorithms, `island` with `wall_follower` ends `TIMEOUT`.

### Task 11: T-011, The `half` robot

**Files:** Create `micromouse_description/config/half.yaml`. Modify `sim.launch.py` only if a size turns out hard-coded; extend `test_world.py` and `test_driving.py` to both robots.

- [ ] **Step 1:** The driving test, parametrized over robots, fails for `half` (unknown robot).
- [ ] **Step 2:** Add `half.yaml`: 0.09, 0.006, 0.025, 0.05, 0.04, and its own speeds and gains. Tolerance 8 mm and 5 degrees. If 2 ms is unstable, add `physics_step` to the robot files.
- [ ] **Step 3:** Run all four robot and algorithm combinations on `simple`; the table of results goes to the session note.

### Task 12: T-012, README and guide

**Files:** Create `docs/guide/{what-is-micromouse,architecture,flood-fill,staying-centred,add-an-algorithm,add-a-robot,troubleshooting}.md`. Modify `README.md`, `docs/sources.md`, `docs/Home.md`.

- [ ] **Step 1:** Write the guide. Flood fill has a worked example whose numbers come from the T-007 test. It says one search and return do not guarantee the shortest path; that real mice use separate infrared sensors; that windows slow the simulation, with the measured figure. Troubleshooting: `GALLIUM_DRIVER=d3d12` to use the graphics card in WSL2 (tested on AMD only), RViz under Wayland, `gui:=false`, two launches at once mixing topics.
- [ ] **Step 2:** README: what it is, quick start for Ubuntu 26.04 native or WSL2, launch options, guide links.
- [ ] **Step 3:** Follow the README literally in a fresh `ros:lyrical` container or clean clone, and follow `add-an-algorithm` with a throwaway algorithm. `content-reviewer` checks facts and sources.

### Task 14: T-014, release v0.1 (after T-013, the owner's review of the guide and README)

- [ ] Record one run for the README (the owner records the screen, or approves the recording), set version 0.1.0 in every `package.xml` and `setup.py`, and ask the owner before creating the tag and the GitHub release.
