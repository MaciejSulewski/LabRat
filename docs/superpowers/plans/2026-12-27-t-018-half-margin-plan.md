# T-018 `half` drives with a clear margin: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ten runs in a row of `half` on both routes of `test_driving.py` stay below 7 mm.

**Architecture:** `motion` ends a drive when no more than `DRIVE_DONE` is left. That was 2 mm, so every move of both robots stopped about 2 mm short, on top of the 2 % by which the wheels count too much. A smaller number removes that part of the error. Nothing else changes.

**Tech Stack:** ROS 2 Lyrical, `rclpy`, Gazebo 10, pytest, launch_testing.

**Spec:** [[2026-12-26-labrat-design]] (`motion` keeps the robot centred); the ledger line of T-018 and the numbers in [[2026-12-27]].

## Measured before planning (2026-12-27)

The driving test with the true error split into along and across the corridor, `half`:

- Every one of the 34 stops of one run was short except a turn on the spot. With a wall ahead, where the wheel error is corrected, by 1.3 to 2.6 mm: that is `DRIVE_DONE`. With no wall ahead by 2.5 to 6.7 mm.
- Worst place of the run, in mm (`DRIVE_DONE` 0.5 mm from a prototype):

| Robot | Route | 2 mm, as now | 0.5 mm | 0.5 mm, no correction at wall ends |
|---|---|---|---|---|
| `half` | `tiny` | 5.1 | 3.5 | 3.5 and 3.9 |
| `half` | `island` | 6.7 | 2.6 | 8.0 and 6.9 |
| `classic` | `tiny` | not run | 7.0 | 9.7 |
| `classic` | `island` | not run | 7.5 | 23.7 |

- So `classic` on `island` is what shows a lost correction (limit 15 mm). `half` shows it only sometimes, whatever its limit.

## Global Constraints

- `motion` must not subscribe to `/ground_truth` or know the maze.
- Metres, radians, seconds. Style: `ament_flake8`, 99 columns, single quotes, plain names, a comment where the reason is not obvious.
- Every new check is shown failing once against a deliberate break, then restored.
- Run `colcon` from `~/ros2_ws` with `--base-paths src/LabRat`, one build at a time. No more than two simulations at once.

---

### Task 1: Stop where the cell is, not 2 mm before it

**Files:**
- Modify: `micromouse_control/micromouse_control/motion.py`, `micromouse_bringup/test/test_driving.py`, `docs/guide/staying-centred.md`, `docs/guide/add-a-robot.md`
- Test: `micromouse_control/test/test_motion.py`

- [ ] **Step 1: Failing test.** In `test_one_cell_north` the last place of the mouse is checked with `abs=0.004`. Make it `abs=0.001`. With perfect wheels it stops 1.6 to 2 mm short today, so the test fails.
- [ ] **Step 2:** `DRIVE_DONE = 0.0005` in `motion.py`. The comment above it also says why it is so small: what is left here is missing from every move. (At `SLOWEST`, 0.02 m/s, the mouse drives 0.4 mm between two scans, so it cannot jump over the window.) The package tests pass.
- [ ] **Step 3: Limits.** **[call]** In `test_driving.py` the limit of `half` with no wall ahead goes from 0.008 to 0.007, the number of the ledger; its other limit and those of `classic` stay. The comment above `PLACE_LIMITS` adds that `classic` on `island` is the run that shows a lost correction at wall ends (24 mm without it). In the guide:
  - `staying-centred.md`: 7 mm for `half` in the table. After the sentence on 13 mm and 6 mm: those runs are older than a change that makes every move end about 1.5 mm closer to the middle. In "What is left", `classic` loses roughly 3 mm per cell, measured on the two routes of the driving test (the sentence in brackets goes).
  - `add-a-robot.md`: 0.007 for `half` in the `PLACE_LIMITS` line.
- [ ] **Step 4:** `ament_flake8` is clean; commit `fix: stop at the middle of the cell, not 2 mm before it (T-018)`.

## After Task 1 (orchestrator)

- `half` on both routes ten times, `classic` three times, on the branch head. All of `half` below 7 mm. The table goes to the PR and the session note.
- `python3 scripts/verify.py`.
