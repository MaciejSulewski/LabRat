# T-021 A run that is easy to watch

> **For agentic workers:** use superpowers:subagent-driven-development. One task.

**Goal:** the owner's remarks after the first run with both windows: Gazebo starts far away, walls and mouse are black, RViz does not show what the mouse sees.

**Spec:** none; a simple task (CLAUDE.md, "Per task").

## Global Constraints

- Only what is drawn changes. No change to collisions, sensors, physics or control.
- CPU lidar only (ADR-002). No new dependency.
- Lint is `ament_flake8`: single quotes, 99 columns. Plain names, short functions.
- The docs never describe something the code does not do.

## Review Focus

- Mazes that are not square, and both robots (cells of 0.18 and 0.09 m): the whole maze is in view.
- The temporary file is removed when the launch ends, as the RViz one is.
- `gui:=false` and `rviz:=false` still start nothing of that window and write no file for it.
- A Gazebo update that changes the installed `gui.config`: a clear error, not a silent default view.

## Task 1: Camera, colours, lidar points

**Files:**
- Modify: `micromouse_bringup/micromouse_bringup/options.py`, `micromouse_bringup/launch/sim.launch.py`
- Modify: `micromouse_gazebo/micromouse_gazebo/world.py`, `micromouse_description/urdf/micromouse.urdf.xacro`
- Modify: `micromouse_bringup/config/sim.rviz`, `README.md` ("What you see")
- Test: `micromouse_bringup/test/test_options.py`, `test_launch.py`, `micromouse_gazebo/test/test_world.py`

**Camera [call]:** `options.py` gets `gazebo_camera(maze_name: str, robot_name: str) -> str`, the
text of a `camera_pose` (`x y z roll pitch yaw`). With `side` the longer side of the maze in
metres, `pitch = 0.9` rad and `distance = 1.5 * side`: x = width / 2,
y = height / 2 - distance * cos(pitch), z = distance * sin(pitch), roll 0, yaw pi / 2.
So the camera looks north, as the RViz map does. `start_window` reads the installed
`share/gz/gz-sim/gui/gui.config` of `gz_sim_vendor`, replaces the one
`<camera_pose>...</camera_pose>` (text substitution: the file has several roots and is no XML
document; raise `RuntimeError` unless there is exactly one), writes a temporary file and starts
the window with `--gui-config <file>`. Delete the file on shutdown, as `start_rviz` does.
The distance may be tuned after looking at the window.

- [ ] Test in `test_options.py`: for `tiny`/`classic`, `simple`/`half` and a 3 x 2 maze (as in
  `test_rviz_view_of_a_maze_that_is_not_square`), x is width / 2, y is below height / 2,
  z > 0, and the line from the camera along pitch and yaw meets the floor in the middle of the maze.
- [ ] Test in `test_launch.py`, beside the existing tests of the window and of RViz: the window
  command carries `--gui-config`, the file holds the camera pose and is removed at shutdown.

**Colours [call]:** walls with white sides (ambient and diffuse `0.9 0.9 0.9 1`) up to 0.9 of their
height and a red top (`0.9 0.1 0.1 1`), visuals only; floor unchanged, mouse body
blue (`0.1 0.4 0.9 1`), wheels orange (`1 0.5 0 1`). The mouse must have these colours in both
windows: in the URDF a `<material><color rgba>` per visual (RViz), and for Gazebo whatever it needs
so that `gz sdf -p` of the expanded URDF shows the colours.

- [ ] Test in `test_world.py`: every wall visual has that material; every URDF visual has a colour
  and the SDF conversion keeps it.

**Lidar points:** in `sim.rviz` a `rviz_default_plugins/LaserScan` display on `/scan`: flat squares of
0.015 m, one flat colour, yellow, unlike the red walls and the green path.

- [ ] Test in `test_launch.py`: the installed `sim.rviz` has that display on `/scan`.

**Text:** one or two sentences in README "What you see": the Gazebo view is at an angle; RViz marks
in yellow the points where the lidar's five beams hit.

- [ ] Each test is shown failing once, then passing. Commit in small Conventional Commits.
