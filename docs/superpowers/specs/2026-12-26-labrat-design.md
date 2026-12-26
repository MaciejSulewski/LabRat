# LabRat, a micromouse simulator: design

Status: approved by the owner on 2026-12-26. Design calls made without the owner are marked **[call]**. Amended by [[ADR-002 CPU lidar]]: no software rendering and no `sensor_rendering` option. The `gpu_lidar` crash measured below did not repeat later the same day; see the ADR.

## Why

The owner wants to learn about micromouse robots, see how work with ROS 2 and with Claude goes, and end up with a polished, documented ROS 2 simulation project worth showing to others. It is for learning and for fun. The owner knows ROS 1 and ROS 2 from drone projects and has seen micromouse at a competition, but has not built one.

Claude writes all the code. The owner reviews, decides and must be able to explain the result.

## Goals

1. One command starts a run with a chosen maze, robot and algorithm:
   `ros2 launch micromouse_bringup sim.launch.py maze:=simple robot:=classic algorithm:=flood_fill`
2. The robot does not know the walls. It senses them, searches for a way to the goal, drives back and does a faster run. As in a contest, it is told three facts at the start and nothing else: the maze size, its start cell and heading, and the goal cells **[call]**.
3. Two robots of different size and two algorithms, all four combinations working.
4. Adding an algorithm means adding one small Python file, with no ROS knowledge needed.
5. A visitor to the repository understands what it is within a minute and can run it from the README.

**Success for v0.1:** from a fresh clone, the README steps lead to the classic robot solving `simple` with flood fill in Gazebo, with the discovered maze visible in RViz and a result printed at the end. The guide explains every part of that run.

## Non-goals for v0.1

- A maze editor, bulk import of maze collections, more robots, diagonal driving, curved turns. These are later versions; the design only keeps the door open.
- Real hardware, SLAM, Nav2, `ros2_control`.
- A Docker image or dev container for users **[call]**. v0.1 supports Ubuntu 26.04 with ROS 2 Lyrical, native or in WSL2; CI proves the install steps on a clean system.
- A documentation website. The docs are Markdown in the repository.
- Benchmark-grade comparison of algorithms.

## Anti-goals

It fails, even if all of it works, when:

- it looks good but the owner cannot explain the code;
- the algorithm or the robot secretly uses the true maze or the true pose;
- it runs only on the owner's machine;
- the documentation describes something the code does not do.

## Constraints

- ROS 2 Lyrical, Ubuntu 26.04, Gazebo (`gz sim` 10), Python 3.14. Machine: WSL2, 6 cores, 8 GB RAM, integrated AMD graphics.
- Measured on 2026-12-26: the `gpu_lidar` sensor crashes the Gazebo server on the AMD driver (5 of 5 sequential runs, also with Gazebo's own example world) and works with software rendering (5 of 5). With 250 walls, a 2 ms step, one 5-ray sensor at 50 Hz and no window, the simulation ran at about 1.8 times real time.
- The Gazebo window works on the AMD driver (the owner's observation, default world).
- Documentation and code in English. Code licence: the repository's existing `LICENSE`.

## Approaches

- **A. Gazebo physics with our own distance sensor node.** Independent of graphics, but a sensor model to write and maintain.
- **B. Everything in Gazebo (picked by the owner).** The standard way to work with ROS 2 and Gazebo, least own code, sensor noise built in. Needs software rendering for the server on this machine.
- **C. Own 2D simulator with RViz.** Fastest and simplest, but simplified physics and a weaker showcase.

If B's split (server with software rendering, window on the AMD driver) fails in the first simulation task, the project falls back to A. Only the sensor source changes; the topic stays the same. The proof also covers **[call]**:

- **CI:** if software rendering works here but not in CI, B stays and the end-to-end test runs only in the local `verify`, stated openly in the README.
- **Speed:** the default launch with both windows should reach about real time on this machine. If it does not, first simplify the walls and lower the sensor rate; `gui:=false` is the documented way out. Slow windows alone do not trigger A.

## How a run looks

1. Gazebo opens with the maze and the robot in the start cell, RViz with an empty grid.
2. **Search:** the robot drives cell by cell. Each wall it senses appears in RViz, with the flood fill distances and its path.
3. **Return:** at the goal it turns round and drives back to the start, still learning walls.
4. **Speed run:** it drives the shortest path through cells it knows, faster, with straight cells joined into one move. One search and one return do not guarantee the shortest path of the whole maze; the guide says so **[call]**.
5. The terminal prints the result: search time, speed run time, cells visited, path length. The launch stays open until Ctrl+C.

The wall follower keeps no map, so its run ends at the goal after step 2 **[call]**.

## Packages

| Package | Content | Depends on ROS |
|---|---|---|
| `micromouse_msgs` | the messages and the action below | yes |
| `micromouse_core` | maze model, maze file parser, algorithms, offline runner, maze files | no `rclpy` |
| `micromouse_description` | one robot xacro, one parameter file per robot | yes |
| `micromouse_gazebo` | maze file to SDF world, bridge configuration | yes |
| `micromouse_control` | nodes `motion`, `navigator`, `referee` | yes |
| `micromouse_bringup` | launch files, RViz configuration, the end-to-end test | yes |

`micromouse_msgs` is `ament_cmake`; the rest are `ament_python` **[call]**. Python is fast enough for one robot at 50 Hz, and readable code matters more here than speed.

## Data flow

```
Gazebo --/scan, /imu, /odom--> motion --/walls--> navigator --uses--> algorithm (plain Python)
   ^                             |  ^                 |
   +-----------/cmd_vel----------+  +--Move action----+--/known_maze--> RViz
Gazebo --/ground_truth--> referee --/run_result--> terminal
```

- **`motion`** is the only node that knows sensors and wheels. It serves the `Move` action: turn to a heading, or drive forward N cells. It keeps the robot centred using side walls, corrects its position with front walls, and publishes which walls surround the current cell.
- **`navigator`** owns the known maze and the phase (search, return, speed run). It gets the three start facts as parameters from the launch file and never opens the maze file. It asks the algorithm for the next step and sends it as a `Move` goal.
- **`referee`** is the only node that reads the true pose. It measures times the way a contest does: from leaving the start cell to entering the goal. Nothing it publishes is used for driving.
- All nodes use simulation time.

### Interfaces

- `Move.action`: goal: absolute heading (N, E, S, W), number of cells (0 = turn only), speed profile (`search` or `fast`). Result: success, reached cell. Feedback: current cell.
- `Walls.msg`: header, cell, and for each of the four sides: unknown, open or wall.
- `KnownMaze.msg`: size, walls, the algorithm's cell values, path, phase.
- `RunResult.msg`: maze, robot, algorithm, outcome, times, cells visited, path length.

Exact fields are the builder's.

## Mazes

- **File format:** the plain-text format used by the public `micromouseonline/mazefiles` collection (`o` posts, `---` and `|` walls, `S` start, `G` goal). Existing mazes then load without a converter, and a later editor only has to write this format.
- **Checks:** the parser rejects broken files with the line number: uneven rows, a missing outer wall, no start or goal, an unreachable goal.
- **Start and goal:** the start is a corner cell with one exit; the goal is any connected group of `G` cells.
- **Mazes in v0.1 [call]:** `tiny` (4x4, for the end-to-end test), `simple` (8x8, the default, solvable by both algorithms), `island` (8x8, where the wall follower goes round forever; shows why flood fill exists). We draw all three ourselves.
- The world is generated at launch from the maze file and the robot's cell size. Generated worlds are not committed.

## Robots

Both are two-wheeled, with a low-friction support point, wheel odometry, an IMU and one forward-mounted distance sensor with five beams (left, front-left, front, front-right, right) **[call]**. Real mice use separate infrared sensors; the guide says so.

| | `classic` | `half` |
|---|---|---|
| Cell | 180 mm | 90 mm |
| Wall thickness, height | 12 mm, 50 mm | 6 mm, 25 mm |
| Body, roughly | 100 x 80 mm | 50 x 40 mm |

Dimensions of cells and walls are checked against public contest rules and recorded in `docs/sources.md`. Body size, mass, speeds and gains are the builder's. Choosing the robot sets the cell size, so a robot always fits its maze.

Sensor noise and wheel odometry error are on by default: correcting them is what makes micromouse interesting. Odometry error comes from wheel slip plus a small fixed difference between the real wheel size and the one the odometry assumes, set per robot **[call]**. No extra noise node.

## Algorithms

- An algorithm is one Python file in `micromouse_core`, chosen by file name. Input: the known maze, the current cell and heading, the target cells. Output: the heading to go next, or "no way". It may also expose a value per cell for RViz.
- It never sees the true maze, sensors or metres.
- **`wall_follower`:** keeps to the left wall, no map.
- **`flood_fill`:** distances from the target through walls known so far, unknown walls count as open, recomputed after each new wall.
- **Offline runner:** `ros2 run micromouse_core solve --maze simple --algorithm flood_fill` runs an algorithm on a perfect grid without Gazebo and prints the maze with the path. `--all` prints a table of every algorithm on every maze. An algorithm that exceeds a step limit is reported as "did not finish".

## Launch options

`maze`, `robot`, `algorithm`, `gui` (default true), `rviz` (default true), `sensor_rendering` (`software` by default, `gpu` for machines where it works), `seed` for the noise if Gazebo allows it. An unknown name stops the launch and lists the valid ones. The rendering settings apply only to the Gazebo server process and never touch the user's shell configuration.

## When something goes wrong

- A `Move` that makes no progress for a few seconds fails; the robot stops, and the run ends as `STUCK`.
- No sensor data at start: `motion` says which topic is missing instead of waiting silently.
- A wall contradicting an earlier reading: the newer reading wins and a warning is logged.
- No route to the goal in the known maze: the run ends as `NO_ROUTE`.
- A total time limit ends the run as `TIMEOUT`; this is also how the wall follower ends on `island`.

## Tests

- **`micromouse_core`:** parser (good and broken files), both algorithms on all mazes, including flood fill's speed run against an independent shortest path on the same known maze, and the expected wall follower failure on `island`.
- **World generator:** wall count and positions for `tiny`, for both cell sizes.
- **Motion maths:** wall detection and centring as plain functions with fixed inputs.
- **End to end:** headless Gazebo, `tiny`, `classic`, flood fill; must reach the goal, return and finish the speed run. Runs in `verify` and in CI with software rendering. The other combinations on `simple` are checked by hand before v0.1 and recorded in the session note.

## Documentation

- **README:** one recording of a run, what this is, quick start, the launch options, links to the guide.
- **`docs/guide/`:** what micromouse is; architecture; how flood fill works, with a worked example; how the robot stays centred; add an algorithm; add a robot; troubleshooting graphics on WSL.
- Contest facts and formulas have a public source in `docs/sources.md`.

## Process

As in the owner's iso20022-edu project, set up separately (ADR-001): ledger, ADRs, session notes, one PR per task, reviews, `verify`, delegated merging. After approval: an implementation plan, then the tasks.

Order **[call]**: simulation proof (server and window split), core with offline runner, robot and world, motion, navigator and referee, second robot, documentation and release. Later versions: maze import and collections, maze editor, more robots and algorithms, faster driving.

## Risks

- **Graphics on WSL:** see Approaches; proven or replaced first.
- **The half-size robot is small for the physics step:** if it is unstable, use a shorter step for that robot and accept slower simulation.
- **CI without a graphics card:** software rendering in the container is not yet proven; the first simulation task proves it.

## Left to the builder

Exact message fields, gains, speeds, masses, colours, RViz layout, file layout inside packages, time limits.
