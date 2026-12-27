# Project Plan

LabRat simulates micromouse robots: they explore an unknown maze, find the goal, return and race. The owner wants to learn about micromouse, about ROS 2 and about working with Claude, and to have a polished project to show.

The design of v0.1 is approved: [[2026-12-26-labrat-design]]. It is built from [[2026-12-26-labrat-v01-plan]], task by task in [[Ledger]].

## Phases

- **0:** setup, design, plan.
- **1:** the maze model, algorithms and offline runner, no ROS needed.
- **2:** the simulated robot: world, motion, navigation, a complete run.
- **3:** second robot, guide, release v0.1.
- **later:** Docker image, maze import and editor, more robots and algorithms.

## Code map

`micromouse_core` is complete for v0.1. `micromouse_description`, `micromouse_gazebo` and `micromouse_bringup` hold the maze world, the robots `classic` and `half`, the launch files and the RViz view. `micromouse_msgs` holds the `Walls`, `KnownMaze` and `RunResult` messages and the `Move` action. `micromouse_control` holds the `motion`, `navigator` and `referee` nodes. The run is complete: `sim.launch.py` searches the maze, returns, does a speed run and prints the result.

```
LabRat/                 cloned into ~/ros2_ws/src
  .claude/              agents, skills, guard hook
  .github/              CI, dependabot
  docs/                 this vault
  scripts/verify.py     every gate; CI runs the same script (docs/ only: ledger check)
  scripts/check_ledger.py
  micromouse_core/         mazes, algorithms, mission, offline runner (no ROS)
  micromouse_msgs/         messages and the Move action
  micromouse_description/  robot model, one parameter file per robot
  micromouse_gazebo/       maze to Gazebo world, bridge
  micromouse_control/      motion, navigator, referee
  micromouse_bringup/      launch file, RViz, end-to-end test
```
