# T-019 The review remarks left open: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every remark in a "Deferred minors" list of [[2026-12-26]] and [[2026-12-27]], and the Minors of T-018, T-017 and T-016, is fixed or closed with a reason.

**Architecture:** Small fixes and tests in the places the remarks name. No new files, options or parameters.

**Tech Stack:** Python, `rclpy`, pytest, launch_testing.

**Spec:** the ledger line of T-019.

## Closed without a change [call]

| Remark | Reason |
|---|---|
| T-001 guard hook: `sudo git`, `bash -c`, apostrophe in a heredoc | It is a backstop, not a sandbox (accepted then, unchanged). The same gaps in another repository are not a matter of this one. |
| T-005 `Maze.sides` is public | Nothing outside `maze.py` uses it. |
| T-008 `create` exits 0 when Gazebo rejects the model | Then no `/scan` comes, and `motion` names it after 5 s. |
| T-008 small margin of the wheel error in the smoke test | It has not failed since. A wider bound would accept a mouse without the error. |
| T-009 Ctrl+C on `motion` alone sends no last zero speed | ROS is already shut down at that point, and the launch ends the simulation with it. |
| T-009, T-010 Ctrl+C while a message is taken, or twice | `spin.py` ignores the error of the shutdown, with a test. A second Ctrl+C is meant to end a program at once. |
| T-010 `referee` fails on `FINISHED` with an empty path | `Mission` has at least the start cell in its path. A guard would hide a fault. |
| T-015 no cap on the correction at a wall end | None was wrong in 351 moves. T-017 leaves out ends between scans far apart, the one case seen. A cap would need a number nobody has measured. |
| T-011 `classic` not compared at 50 and 100 Hz | Its worst stop today was 9.7 mm, its limit is 15 mm. |
| T-011 `SLOWEST`, `DRIVE_DONE`, `DRIVE_PROGRESS`, `*_TRUST` do not follow the size | `DRIVE_DONE` was the one that hurt `half` (T-018). Both robots now stay well inside their limits with the same numbers. |
| T-017 `begins` follows the last command, not the true direction, for one scan after a change of direction | Under 1 mm of travel, at one place in a cell, after a pause. The sign of the way driven is no better, because the wall ahead moves the pose too. |
| T-017 a turn may end on a yaw that is old after a pause | The gyro catches up in the next control steps, and the next move starts with a turn to its heading. Older than T-017 and never seen. |

## Global Constraints

- `micromouse_core` never imports `rclpy`. `motion` and `navigator` never use `/ground_truth` or the maze name.
- Metres, radians, seconds. Style: `ament_flake8`, 99 columns, single quotes, plain names, short functions, a comment where the reason is not obvious.
- Every new check is shown failing once against a deliberate break, then restored; quote the failing line.
- Tests that start Gazebo have their own `GZ_PARTITION` and `ROS_DOMAIN_ID` and a time limit. No more than two simulations at once; one `colcon` build at a time, from `~/ros2_ws` with `--base-paths src/LabRat`.
- The docs never describe something the code does not do.

---

### Task 1: Fast tests and small fixes without Gazebo

**Files:**
- Modify: `micromouse_core/micromouse_core/mission.py`, `scripts/verify.py`, `micromouse_control/micromouse_control/spin.py` (only if step 6 finds a cause)
- Test: `micromouse_core/test/test_mission.py`, `micromouse_control/test/{test_motion,test_markers}.py`, `scripts/test_verify.py`

- [ ] **Step 1: `side_limit` (T-011, first).** A test in `test_motion.py` that `motion` hands the `side_limit` of its parameters to the pose: with two different values, one wild side reading moves the pose by two different amounts, each `SIDE_TRUST * side_limit`. It fails when `_correct_pose` passes a constant.
- [ ] **Step 2: `steer_gain` (T-009).** A test that a mouse that starts beside the centre line drives back to it, with side walls whose ranges follow its true `x`. It fails with `steer_gain` 0.0.
- [ ] **Step 3: `speed_path` (T-007).** Arriving in the cell the mouse is already in counts that cell once in `speed_path`. Failing test first, then the fix in `Mission`.
- [ ] **Step 4: Cell values (T-010).** `cell_values` with a whole number outside int32 raises the `AlgorithmError` that names the algorithm, like other wrong values. Failing test first.
- [ ] **Step 5: `verify.py` (T-005).** An empty or cut-off `pytest.xml` counts as "no tests" and gives a `FAIL colcon-test` row, no traceback. Tests: such a file; `main()` deletes results of an earlier run before `colcon test`; a `colcon-test` gate that succeeds but leaves no result fails.
- [ ] **Step 6: Traceback at shutdown (T-011).** `motion` sometimes prints `'Task' object has no attribute '_exception'` when it is stopped. Find in the installed `rclpy` where it comes from. If a small change in `spin.py` prevents it, make it, with a test in the style of `test_only_an_error_of_the_shutdown_is_ignored`. If it is a fault of `rclpy` that we cannot catch, change nothing and explain in the report.
- [ ] **Step 7: Markers (T-010).** A test of the line width, the text height and that every marker is opaque.
- [ ] **Step 8:** Tests of the touched packages and `scripts` pass, `ament_flake8` is clean; commit in two or three small commits.

### Task 2: Tests with Gazebo

**Files:**
- Test: `micromouse_bringup/test/{test_end_to_end,test_sim_smoke,test_launch,test_driving}.py`

- [ ] **Step 1: End to end with both robots (T-011).** `test_end_to_end.py` runs for `classic` and `half` with `launch_testing.parametrize`, each with its own partition, like `test_driving.py`. The comment "the mouse must have done no other" becomes true: the test compares two counts, so it says that (T-010).
- [ ] **Step 2: Rate of `/odom` (T-011).** The smoke test checks that `/odom` comes every 10 ms of simulated time (the middle of the gaps between stamps, tolerance 1 ms). It fails with 50 Hz in the model.
- [ ] **Step 3: Repeated assert (T-011).** `test_launch.py` says one thing twice, in the windows or RViz tests; keep one. If you find none, say so.
- [ ] **Step 4: One number (T-018).** The comments above `ISLAND` and `PLACE_LIMITS` in `test_driving.py` say 25 and 24 mm for the same case. Keep it once, "about 24 mm".
- [ ] **Step 5: Never shown failing (T-008).** Break each of these once, run the test that covers it, quote the failing line, restore: number of ranges, frame id of the scan, joint names, "drove north" (all `test_sim_smoke.py`), and `dart`, the 2 ms step, the wheel radius in the model (`test_world.py`). A check that cannot be broken this way goes into the report.
- [ ] **Step 6:** The changed tests pass, `ament_flake8` is clean; commit.

### Task 3: Texts

**Files:**
- Modify: `README.md`, `docs/guide/{staying-centred,add-a-robot,add-an-algorithm,troubleshooting}.md`

- [ ] **Step 1: README (T-012).** Say that the green line in RViz shows the search path, then the speed run, and leaves out the way back. The sample output comes from the `classic` `flood_fill` run in the table below.
- [ ] **Step 2: `staying-centred.md` (T-018).** `classic` stops 3 to 3.5 mm shorter with every such cell, mostly because the wheels count 2 % too much; "measured on the two routes of the driving test" is a sentence of its own. The worst errors come from the runs below, one per robot and algorithm, and the sentence about older runs goes.
- [ ] **Step 3: `add-a-robot.md` (T-018).** The same worst errors. The limits for another size: start from limits scaled with the cell; those of `half` are about half of those of `classic`.
- [ ] **Step 4: `add-an-algorithm.md` (T-010).** The numbers of `cell_values` must be whole and fit in 32 bits (int32), or the run ends with an error that names the algorithm. One sentence, where the page describes `cell_values`.
- [ ] **Step 5: `troubleshooting.md` (T-010).** After Ctrl+C the launch prints `process[...] was required`. That is normal: each node ends the launch when it ends.
- [ ] **Step 6:** `python3 scripts/check_ledger.py` passes, links work; commit `docs: ...`.

## Runs for Task 3 (2026-12-27)

One complete run each on `simple`, without windows, two at a time, on the code of T-016 (T-018 and T-017 included). Simulated seconds; distance to the middle of the cell when `/walls` was sent.

| Robot | Algorithm | Search | Speed run | Cells visited | Path | Worst place |
|---|---|---|---|---|---|---|
| `classic` | `flood_fill` | 52.36 | 30.36 | 37 | 22 | 11.7 mm |
| `classic` | `wall_follower` | 94.82 | none | 45 | 56 | 10.9 mm |
| `half` | `flood_fill` | 44.88 | 25.98 | 37 | 22 | 5.3 mm |
| `half` | `wall_follower` | 80.52 | none | 44 | 56 | 5.3 mm |

All ended with `FINISHED`. Without any error the wall follower visits 45 cells; why the referee counted 44 for `half` is not known.
