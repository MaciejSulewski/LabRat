# Architecture

This page answers: which programs run during a simulation, what does each of them know, and how do they work together?

## Four ROS 2 words

- A **node** is a program that takes part in a ROS 2 system.
- A **topic** is a named channel, such as `/scan`. Nodes publish messages to it, and other nodes subscribe to it.
- An **action** is a request that takes a while, such as "drive two cells". The caller sends a goal and gets a result when it is done.
- A **launch file** starts several programs together, with their settings.

Gazebo is the simulator. It moves the robot and computes what its sensors see.

## Who talks to whom

```
             /scan, /imu, /odom             /walls
   Gazebo ----------------------> motion ------------> navigator <---> algorithm
      ^                           |    ^                |     |        (plain Python)
      |         /cmd_vel          |    |  /move action  |     |
      +---------------------------+    +----------------+     +--> /known_maze_markers --> RViz
                                                              |
                                                              | /known_maze
             /ground_truth                                    v
   Gazebo -------------------------------------------------> referee --> /run_result, terminal
```

`/scan` carries the distances to the walls, `/imu` how fast the mouse turns (from the gyroscope), and `/odom` the way the wheels have counted. `/cmd_vel` says how fast the mouse should drive and turn.

RViz is the window that shows what the mouse knows. A bridge, `ros_gz_bridge`, carries the messages between Gazebo and ROS 2. Not in the picture: `motion` also tells RViz where it believes the mouse is, on `/tf`, and RViz also reads `/scan`, to draw where the beams hit.

| Node | Job | What it knows |
|---|---|---|
| `motion` | Turns and drives, keeps the mouse centred, tells which walls it sees | The sensors, the wheels, the sizes in the robot file, the start cell and direction |
| `navigator` | Runs the mission, keeps the map, asks the algorithm | The size of the maze, the start, the goal cells and every wall `motion` has reported |
| `referee` | Takes the times and prints the result | The true position of the mouse, the start and the goal cells |

The **true position** comes from Gazebo on `/ground_truth`. A real mouse has nothing like it, so only `referee` reads it, and nothing that `referee` publishes is used for driving. The launch file reads the maze file, builds the world from it and passes on the facts in the table. `motion` and `navigator` never get its name.

## One move, step by step

1. The mouse reaches the middle of a cell. `motion` stops the wheels.
2. `motion` publishes `/walls`: the cell, and for each of the four sides *open*, *wall* or *unknown*. The side behind the mouse is unknown, because no beam looks back.
3. `motion` also answers the `/move` action: success, and the cell it reached.
4. `navigator` waits until it has both. It stores the walls in its map. If a wall contradicts an earlier reading, the new one wins and a warning is printed. Only the outer wall is never changed.
5. `navigator` asks the algorithm: from this cell, facing this way, where next? The algorithm answers north, east, south or west.
6. `navigator` publishes the map on `/known_maze`, and as a drawing for RViz on `/known_maze_markers`.
7. `navigator` sends the next `/move` goal: a direction, a number of cells, and whether to drive fast.
8. `motion` turns, then drives. Each `/scan` message, 50 per simulated second, is one step of its control: work out the position, choose the speed of the wheels. If `motion` is held up, it skips to the newest scan. Then step 1 comes again.

## Phases and outcomes

A run goes through the phases `SEARCH`, `RETURN` and `SPEED_RUN`. With an algorithm that keeps no map, such as `wall_follower`, it ends after `SEARCH`. It ends with one of these outcomes:

| Outcome | Meaning |
|---|---|
| `FINISHED` | The mouse did all its phases and truly reached the goal |
| `NO_ROUTE` | The algorithm sees no way to go on through the known walls |
| `STUCK` | A move failed, for example because a wall was in the way |
| `TIMEOUT` | The run took 600 simulated seconds, or the plan of the speed run never reached the goal |
| `LOST` | The mouse believes that it finished, but its true position says otherwise |

Only `referee` can say `LOST`, because only it can compare.

## Look at it live

This guide assumes that LabRat is in `~/ros2_ws/src/LabRat` and was built from `~/ros2_ws`. Every terminal needs this first:

```bash
source ~/ros2_ws/install/setup.bash
```

Start a run in one terminal. This one opens no windows:

```bash
ros2 launch micromouse_bringup sim.launch.py maze:=tiny gui:=false rviz:=false
```

In a second terminal, look at the map the mouse has now, and at the result once the run is over:

```bash
ros2 topic echo /known_maze --once
ros2 topic echo /run_result --once
```

Both topics keep their last message, so you can ask after it was sent. `/run_result` prints nothing before the end of the run. The launch stays open until you press Ctrl+C.

## The packages

| Package | Content |
|---|---|
| [`micromouse_core`](../../micromouse_core) | Mazes, algorithms, the mission and a runner without Gazebo. Its code uses no ROS nodes |
| [`micromouse_msgs`](../../micromouse_msgs) | The messages and the `Move` action |
| [`micromouse_description`](../../micromouse_description) | One robot model and a file of numbers per robot |
| [`micromouse_gazebo`](../../micromouse_gazebo) | Turns a maze file into a Gazebo world; the settings of the bridge |
| [`micromouse_control`](../../micromouse_control) | The nodes `motion`, `navigator` and `referee` |
| [`micromouse_bringup`](../../micromouse_bringup) | The launch files, the RViz view and the tests that start Gazebo |

Next: [How flood fill works](flood-fill.md), the algorithm that `navigator` asks by default.
