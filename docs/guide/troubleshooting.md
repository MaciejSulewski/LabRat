# Troubleshooting

This page answers: what can go wrong when you run LabRat, and what helps?

All commands assume `source ~/ros2_ws/install/setup.bash` in the terminal you use.

## The simulation is slow

The mouse may drive in slow motion. Times in LabRat are simulated seconds, so a slow computer mostly just makes you wait longer. One exception: if `motion` is held up just before the end of a move, the mouse drives too far and has to come back, or the move fails; see "A late stop" in [How the mouse stays centred](staying-centred.md).

The Gazebo window costs most. Measured on `simple` with `half` on the development machine (WSL2, 6 cores, integrated AMD graphics), 2 or 3 samples of 20 s each:

| Windows | Simulated time / real time |
|---|---|
| None | 0.91, 0.91 |
| RViz | 0.92, 0.96 |
| Gazebo | 0.77, 0.73, 0.46 |
| Both | 0.74, 0.56 |

The figures vary a lot. RViz made no visible difference in these samples. In an earlier measurement with `classic`, RViz alone gave 0.62 and 0.76, but there was no run without windows beside it to compare. To run without the Gazebo window, and still see the map in RViz:

```bash
ros2 launch micromouse_bringup sim.launch.py gui:=false
```

`rviz:=false` turns off the other window as well.

## Graphics on WSL2

On WSL2 the windows may be drawn by the processor instead of the graphics card. To see which one it is (`glxinfo` is in the package `mesa-utils`):

```bash
glxinfo -B | grep "OpenGL renderer"
```

`llvmpipe` means the processor. This makes programs use the graphics card:

```bash
export GALLIUM_DRIVER=d3d12
```

Now `glxinfo` should name your card, for example `D3D12 (AMD Radeon(TM) Graphics)`. This was tested with an AMD card only. The setting holds for this terminal, so start LabRat from it.

The simulation itself needs no graphics card, not even for the distance sensor. Only the windows do.

## RViz does not start under Wayland

RViz ends at once under Wayland, a system that draws windows on Linux. `sim.launch.py` handles this. If you start RViz by hand, tell it to use the older X11:

```bash
QT_QPA_PLATFORM=xcb rviz2
```

## Two runs at the same time

Two launches on one computer use the same topic names, so each mouse gets the other one's messages. Give the second one its own numbers: `ROS_DOMAIN_ID` separates ROS 2, and `GZ_PARTITION` separates Gazebo. You need both.

```bash
ROS_DOMAIN_ID=7 GZ_PARTITION=second ros2 launch micromouse_bringup sim.launch.py maze:=tiny gui:=false rviz:=false
```

To look at the topics of that run from another terminal, use the same number there:

```bash
ROS_DOMAIN_ID=7 ros2 topic echo /run_result --once
```

If a run behaves strangely, check that no older launch is still open in another terminal.

## Red lines after Ctrl+C

After Ctrl+C the terminal may show lines such as

```
[INFO] [launch]: process[referee-7] was required: shutting down launched system
[ERROR] [navigator-6]: process has died [pid 249547, exit code -2, ...
```

This is normal. Four programs are required: the Gazebo server, `motion`, `navigator` and `referee`. If one of them ends, the whole launch ends, and Ctrl+C ends them all. The launch also ends, and says why, if the mouse cannot be put into the world. Closing RViz or the Gazebo window does not end it. Without Ctrl+C, the first `was required` line names the program that ended first. Look above it for the reason.

## The run does not end with FINISHED

`referee` prints the outcome: `run over: STUCK (maze simple, ...)`. Look at the lines above it, and at the map in RViz.

| Outcome | Where to look |
|---|---|
| `STUCK` | A line `move failed: ...` from `motion` gives the reason: `a wall is in the way`, `stuck in the turn`, `stuck in the drive`, or `no data from /scan` (or `/imu`, `/odom`). If `navigator` alone complains, its line says what did not come |
| `TIMEOUT` | With `wall_follower` on `island` this is expected. Otherwise the algorithm probably drives in circles: try it with `solve`, see [How flood fill works](flood-fill.md). If the mouse never moved, look for a line such as `no /scan for 5 s` |
| `LOST` | The mouse is not where it believes it is. Test how the robot drives, see [Add a robot](add-a-robot.md) |
| `NO_ROUTE` | The algorithm found no way. Either it gave up, or the map has a wall that is not there. Look for `contradicts an earlier reading` in the terminal |

If the launch ended before any result, look for a Python traceback. See the errors in [Add an algorithm](add-an-algorithm.md).

## The Gazebo window stays behind

If you press Ctrl+C in the terminal of the launch, all windows close. If the launch ends in another way, for example because a node ended with an error, the Gazebo window can stay behind and keep the processor busy. This is a known fault. Look for it:

```bash
pgrep -af gz-sim-gui-client
```

Each line starts with the number of a process. One window can give two lines; take the one without `sh -c`. End it with `kill` and that number. Check first that it is not the window of a run that is still going on.

## My changes have no effect

**In a robot file, an algorithm or a maze.** ROS 2 uses the installed copy in `~/ros2_ws/install/`, not the file you changed. Build again:

```bash
cd ~/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build
source install/setup.bash
```

A file you deleted stays installed. Delete it in `~/ros2_ws/install/` too, and for Python files in `~/ros2_ws/build/`.

**In RViz.** The launch gives RViz a temporary copy of the view, fitted to the maze, and deletes it at the end. "Save Config" writes to that copy, so the change is lost. The lasting file is [`micromouse_bringup/config/sim.rviz`](../../micromouse_bringup/config/sim.rviz). Build again after you change it. The launch always sets the middle and the scale of the view itself.

Back to the start: [What is micromouse?](what-is-micromouse.md)
