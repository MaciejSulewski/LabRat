# T-016 The Gazebo window ends with the launch: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When the launch ends for any reason, no process of the Gazebo window is left.

**Architecture:** `gz sim -g` only starts another program, `gz-sim-gui-client`, through a shell. The launch signals the program it started, and the window never hears of it. So `sim.launch.py` starts the window program itself.

**Tech Stack:** ROS 2 Lyrical launch, Gazebo 10, pytest.

**Spec:** the ledger line of T-016.

## Measured before planning (2026-12-27)

One process signalled, as the launch does it, window drawn off-screen (`QT_QPA_PLATFORM=offscreen`):

| Started | SIGINT | SIGTERM |
|---|---|---|
| `gz sim -g` | all three processes still there after 5 s | the first one ends, the shell and the window stay |
| `gz-sim-gui-client` | all gone after 2.3 s | all gone after 2.3 s |

Ctrl+C in a terminal reaches all three processes, which is why that worked.

## Global Constraints

- Style: `ament_flake8`, 99 columns, single quotes, plain names, a comment where the reason is not obvious.
- Tests that start Gazebo have their own `GZ_PARTITION` and `ROS_DOMAIN_ID`, a time limit, and stop only processes they started. No test may open a window on the screen.
- Every new check is shown failing once against a deliberate break, then restored.
- Run `colcon` from `~/ros2_ws` with `--base-paths src/LabRat`, one build at a time. No more than two simulations at once.

---

### Task 1: Start the window program itself

**Files:**
- Modify: `micromouse_bringup/launch/sim.launch.py`, `micromouse_bringup/package.xml`, `docs/guide/troubleshooting.md`
- Test: `micromouse_bringup/test/test_launch.py`

- [ ] **Step 1: Failing test.** `test_dead_navigator_ends_the_launch` runs with `gui:=true` and `QT_QPA_PLATFORM=offscreen` in the environment of the launch, so no window opens. Before the navigator is killed it waits until a process whose command contains `gz-sim-gui-client` carries the partition. After the launch has ended `processes_in(partition)` must be empty, as today. `rviz:=false` stays. It fails now: the window is left.
- [ ] **Step 2:** In `sim.launch.py` the window is started as `gz-sim-gui-client`. The path is found in the package `gz_sim_vendor` (`opt/gz_sim_vendor/libexec/gz/sim*/gz-sim-gui-client` under its prefix, from `ament_index_python`), with no version of Gazebo in our code. If there is not exactly one, the launch ends with a message that says what was looked for. A comment says why not `gz sim -g`. `gz_sim_vendor` becomes an `exec_depend`.
- [ ] **Step 3:** The other tests that look at the command of the window follow. The tests of `test_launch.py` pass; run the changed one ten times in a row.
- [ ] **Step 4:** In `troubleshooting.md` the section "The Gazebo window stays behind" goes: the fault is gone. Look for links to it.
- [ ] **Step 5:** `ament_flake8` is clean; commit `fix: the Gazebo window ends with the launch (T-016)`.

## After Task 1 (orchestrator)

- Once with the real window and RViz, `maze:=tiny`: kill the navigator, nothing is left. Once more to `FINISHED` and Ctrl+C.
- `python3 scripts/verify.py`.
