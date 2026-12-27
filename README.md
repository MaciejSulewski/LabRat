# LabRat

A micromouse simulator for ROS 2 and Gazebo. A micromouse is a small robot that finds its own way through a maze and then drives it as fast as it can. The mouse in LabRat is told the size of the maze, its start cell and the goal, but not where the walls are. It senses them, draws its own map, and plans the fast run with it.

<!-- T-014: the recording of a run goes here. -->

## What you see

Two windows open: Gazebo with the maze and the mouse, and RViz with what the mouse knows. At first the map in RViz shows only the outer wall and what the mouse sees from its start cell. More walls appear in it, in red, as the mouse finds them. A green line shows the way the mouse took, first in the search and later in the speed run. It leaves out the way back. Yellow squares in RViz mark where the five beams of the mouse's distance sensor, a lidar, hit. A square can lie where the map has no red wall yet, because the mouse only adds the walls of the cell it is in. The squares are drawn from where the mouse believes it is, so they can be a little off. Gazebo shows the maze at an angle, so that it looks three-dimensional.

1. **Search.** The mouse drives cell by cell until it finds the goal. The number in each cell is its distance to the goal, as far as the mouse can tell. The numbers can change when it finds a new wall.
2. **Return.** It drives back to the start and learns more walls on the way. The numbers now count the distance to the start.
3. **Speed run.** It drives to the goal again, faster, and only through passages it knows. This is the shortest way in its map, counted in cells, but not always the shortest in the maze: it may not have seen every passage.
4. **Result.** The terminal shows how it went. These are the last lines of a run with the default maze, robot and algorithm, slightly shortened:

```
[referee]: run over: FINISHED (maze simple, robot classic, algorithm flood_fill)
[referee]: search time 52.30 s, speed run time 30.20 s
[referee]: 37 cells visited, path of 22 moves
```

Times are simulated seconds. They differ a little from run to run.

## Quick start

You need Ubuntu 26.04, either on the computer itself or in WSL2 on Windows. Run the commands in one terminal, in this order.

First install ROS 2 Lyrical as [its documentation](https://docs.ros.org/en/lyrical/Get-Started/Installation/Ubuntu-Install-Debs.html) says, the desktop version and also `ros-dev-tools`, which that page offers for building packages. Then load ROS 2 into the terminal:

```bash
source /opt/ros/lyrical/setup.bash
```

Make a workspace, the folder in which ROS 2 packages are built:

```bash
mkdir -p ~/ros2_ws/src
```

Get LabRat:

```bash
git clone https://github.com/MaciejSulewski/LabRat.git ~/ros2_ws/src/LabRat
```

Go to the workspace. The rest is run from there:

```bash
cd ~/ros2_ws
```

`rosdep` installs what LabRat needs, Gazebo included. If you have never used it on this computer, run `sudo rosdep init` once before this:

```bash
rosdep update
```

This one may ask for your password:

```bash
rosdep install --from-paths src --ignore-src -y
```

Build:

```bash
colcon build
```

Load the result into the terminal. In every new terminal, this line is the only one you need before you use LabRat:

```bash
source ~/ros2_ws/install/setup.bash
```

Start a run:

```bash
ros2 launch micromouse_bringup sim.launch.py
```

It takes a few minutes, longer on a slow computer. After the result everything stays open, so that you can look at the map. Ctrl+C in the terminal ends it. If something goes wrong, see [Troubleshooting](docs/guide/troubleshooting.md).

## Launch options

Add an option to the end of the launch command as `name:=value`, for example `maze:=tiny robot:=half`.

| Option | Values | Default | What it sets |
|---|---|---|---|
| `maze` | `tiny`, `simple`, `island` | `simple` | The maze: `tiny` has 4 x 4 cells, the others 8 x 8 |
| `robot` | `classic`, `half` | `classic` | The mouse and the cells that fit it: 18 cm wide for `classic`, 9 cm for `half` |
| `algorithm` | `flood_fill`, `wall_follower` | `flood_fill` | How the mouse chooses its way. `wall_follower` only searches, and on `island` it never finds the goal |
| `gui` | `true`, `false` | `true` | Open the Gazebo window |
| `rviz` | `true`, `false` | `true` | Open the RViz window |

## Guide

The guide explains every part of such a run. You need to know programming, but not micromouse or ROS 2.

1. [What is micromouse?](docs/guide/what-is-micromouse.md): the contest, and what LabRat simplifies.
2. [Architecture](docs/guide/architecture.md): the programs of a run and what each of them knows.
3. [How flood fill works](docs/guide/flood-fill.md): how the mouse finds the goal in a maze it does not know.
4. [How the mouse stays centred](docs/guide/staying-centred.md): how it knows where it is, although wheels and sensors are not exact.
5. [Add an algorithm](docs/guide/add-an-algorithm.md): write your own way of solving the maze, in one Python file.
6. [Add a robot](docs/guide/add-a-robot.md): put in a mouse of your own size.
7. [Troubleshooting](docs/guide/troubleshooting.md): what can go wrong, and what helps.

## Status and licence

**Early.** Both robots run the whole mission in Gazebo. Version 0.1 is not released yet. See the [plan](docs/plan/Project%20Plan.md), the [task ledger](docs/plan/Ledger.md) and [how to contribute](CONTRIBUTING.md).

Licence: [MIT](LICENSE).
