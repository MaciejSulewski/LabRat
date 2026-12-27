# T-017 A mouse that drove too far comes back: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When `motion` is held up just before the end of a move and the mouse drives past the middle of the cell, it drives back, or the move fails.

**Architecture:** Two changes in `motion.py`. A drive is done only when the mouse is close to the middle on both sides; beyond it, `motion` drives slowly backwards. And `motion` keeps only the newest `/scan` and `/odom`: with ten of each in the queue it worked through old scans after a pause and stopped the move on one of them.

**Tech Stack:** ROS 2 Lyrical, `rclpy`, Gazebo 10, pytest, launch_testing.

**Spec:** [[2026-12-26-labrat-design]] (`motion` keeps the robot centred); the ledger line of T-017 and the numbers in [[2026-12-27]].

## Measured with a prototype (2026-12-27)

A pause of 0.35 s put into every move of `half`, 30 mm before its end, on both routes of the driving test. Error along the corridor at the stop:

| | without a wall ahead | with a wall ahead |
|---|---|---|
| as now | 20 to 25 mm too far | 17 mm too far, the nose at the wall |
| drives back, queues of 10 | up to 3 mm | mostly 1 to 2.5 mm, three times 17 mm |
| drives back, newest scan and odometry only | up to 1.7 mm | up to 1.4 mm |

"As now" ended early on both routes, because the mouse pointed too far aside. The last row passed all limits of the driving test.

The fast test of Task 1 gave 24.7 mm in the first two rows and 0.7 to 0.9 mm in the last, three times each.

## Global Constraints

- `motion` must not subscribe to `/ground_truth` or know the maze.
- Metres, radians, seconds. Style: `ament_flake8`, 99 columns, single quotes, plain names, short functions, a comment where the reason is not obvious.
- Every new check is shown failing once against a deliberate break, then restored.
- Run `colcon` from `~/ros2_ws` with `--base-paths src/LabRat`, one build at a time. No more than two simulations at once.

## Review Focus

1. Driving backwards, a side wall that comes into view is one whose *end* was passed: `begins` and `ends` swap in `edge_error`, or the pose jumps by up to 32 mm.
2. No swinging: a normal stop must not turn into forwards and backwards. The mouse moves 0.4 mm between two scans at `SLOWEST`, the window is 1.5 mm.
3. The move must end: `stuck` watches the distance on either side, and what is left may not count as progress when the mouse goes further away.
4. `/imu` keeps its queue: every reading carries a part of the turn, while `/odom` and `/scan` carry a state.

---

### Task 1: Drive back

**Files:**
- Modify: `micromouse_control/micromouse_control/motion.py`, `docs/guide/staying-centred.md`
- Test: `micromouse_control/test/test_motion.py`

- [ ] **Step 1: Failing tests** in `test_motion.py`.
  - `test_a_pause_near_the_end_is_driven_back(mouse, wall_ahead)`, for `wall_ahead` False and True. With a wall ahead the front range is `0.354 - 0.045 - mouse.y` (wall face at 0.354, sensor 0.045 ahead of the axle), else nothing ahead. Start one cell north, spin until `mouse.y > 0.255`, then call `mouse.tick()` 15 times without spinning: the robot drives on for 0.3 s and its messages queue up, as when `motion` is held up. Assert that it is now more than 0.02 past 0.27 (or the test shows nothing), then that the move ends with `(True, 0, 1)`, `mouse.y` within 0.002 of 0.27, and the last speed is `(0.0, 0.0)`.
  - `test_too_far_to_come_back_fails`: the same with no wall ahead and 60 ticks. The mouse is so far past the middle that `stuck_time` ends the move first: the result is not a success and the mouse stands still. If the measured distance needs another number of ticks, take that and say so.
  - A test that an edge seen while driving backwards is corrected the right way round, in the style of `test_two_ends_of_walls`: driving backwards, the beam goes from "no wall" to "wall" 5 mm from where a wall is last seen (0.106 from the middle of a cell); the pose moves by 5 mm and not by about 27 or 32.
- [ ] **Step 2:** They fail. Implement in `motion.py`:
  - `TOO_FAR = 0.001` beside `DRIVE_DONE`, with a comment: this far past the middle the mouse drives back.
  - `_drive`: done when `-TOO_FAR <= to_go <= DRIVE_DONE`; `stuck` gets `abs(to_go)`; past the middle, send `-SLOWEST` with a turn rate towards the heading itself (the steering back to the line works the other way round when driving backwards, so there is none).
  - `Drive` remembers that it drives backwards, for `_correct_edges`.
  - `/odom` and `/scan` are subscribed with a queue of 1, with the reason in a comment. `/imu` stays at 10.
  - Keep `_drive` short; split a function out if it helps to read it.
- [ ] **Step 3:** The package tests pass. Show the new tests failing for each part taken away: no driving back, the queue of `/scan` at 10, `begins` not swapped. Quote the failing lines.
- [ ] **Step 4: Guide.** In `staying-centred.md` "A known fault" becomes **A late stop**: if the computer holds `motion` up just before the end of a move, the wheels keep turning and the mouse drives past the middle. `motion` then uses only the newest scan and drives slowly back; if it does not get there in time (`stuck_time`), the move fails. Then the numbers: a pause of 0.35 s put in on purpose sent `half` 17 to 25 mm too far; with the driving back it stopped within 2 mm along the corridor. No sentence about the 23 mm of the past.
- [ ] **Step 5:** `ament_flake8` is clean; commit `fix: drive back after driving past the middle of the cell (T-017)`.

## After Task 1 (orchestrator)

- The driving test with the pause, once with the real code, both robots; without a pause three times for `half` and once for `classic`.
- `python3 scripts/verify.py`.
