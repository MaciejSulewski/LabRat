# T-020 The wheels slip more in some simulations: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The wheels count 2 % too much in every simulation, as the robot file says, and not 3 % in some.

**Architecture:** The collision shape of the floor becomes a box with its top at z = 0, instead of a plane. Nothing else in the world changes.

**Tech Stack:** Gazebo 10 (DART physics, bullet detector), pytest, launch_testing.

**Spec:** the ledger line of T-020.

## The cause (measured 2026-12-27)

With a plane as floor, the bullet detector reports the contacts of the wheels with an error:

- The depth of a contact came in steps of 61.035 micrometres. That is 1/16384 m, the step of a 32-bit float between 512 and 1024. So the contact seems to be computed with numbers of that size (inferred from the step; the source of the library was not read). At 8 mm wheel radius this is almost 1 %.
- The normals of the contacts were tilted by up to 0.004 instead of pointing straight up, and the mouse crept 60 micrometres in 0.4 s while it stood still.
- The mouse and the floor came in one or the other order in a contact. Each order gave its own slip, and a run kept it from start to end. What decides the order in a launched simulation is not known; it does not matter once the contacts are right.

One simulation without ROS, `half` at 0.1 m/s, distance counted by the wheels / true distance:

| Floor | Mouse put in while running | Mouse in the world file |
|---|---|---|
| plane, as now | 1.0358 | 1.0189 |
| plane, `pgs` solver | 1.0341 | 1.0170 |
| plane, `ode` or `dart` detector (they cannot cast the lidar's rays) | 1.0200 | 1.0200 |
| box 10 x 10 x 0.1 m | 1.0207 | 1.0200 |

`classic` with the plane: 1.0278 and 1.0187; with the box: 1.0203 and 1.0200.

The launched simulation, `half` on `tiny`, 32 of each side by side, the first two cells:

| Floor | About 1.018 | About 1.031 | Second stop, short by |
|---|---|---|---|
| plane | 25 | 7 | 2.8 to 5.8 mm |
| box | 0 | 0 | 3.3 to 3.9 mm |

All 32 with the box: 1.0199 to 1.0211. In the 7 the mouse had settled 26 micrometres behind its start place, in the 25 10 micrometres, with the box not at all.

With the box, the routes of `test_driving.py`, worst stop in mm:

| Robot | Rounds | No wall ahead | Wall ahead | No wall ahead, without the correction at wall ends (one round) |
|---|---|---|---|---|
| `half` | 8 | 5.0 | 3.4 | 9.1 |
| `classic` | 4 | 8.1 | 3.6 | 18.2 |

A fifth round of `classic`, in the test of Task 1, had 8.5 mm on `island`. The smoke test printed 1.0216 or 1.0221 in 25 runs, and 1.0016 in six runs without the wheel error. The box does not slow the simulation down: 1.8 to 2.9 times real time without the cap, the plane 1.6 to 2.9 (six runs each).

## Calls [call]

- A box instead of another detector: only bullet casts the rays of the CPU lidar ([[ADR-002 CPU lidar]]).
- The plane had no end, the box ends 5 m from the corner of the maze. That is 27 cells of `classic`; a contest maze has 16.
- The visual of the floor stays a plane: it has no part in the physics.
- `PLACE_LIMITS` stay as they are. With the box, 8 mm for `half` is above all 120 stops measured and below a run without the correction at wall ends.
- The upper bound of the smoke test goes from 1.05 to 1.025, so that the slip of the plane (1.028 for `classic`) fails it.

## Global Constraints

- Metres, radians, seconds. Style: `ament_flake8`, 99 columns, single quotes, plain names, a comment where the reason is not obvious.
- Every new check is shown failing once against a deliberate break, then restored; quote the failing line.
- Tests that start Gazebo have their own `GZ_PARTITION` and `ROS_DOMAIN_ID` and a time limit. No more than two simulations at once; one `colcon` build at a time, from `~/ros2_ws` with `--base-paths src/LabRat`.
- The docs never describe something the code does not do.

---

### Task 1: The floor is a box

**Files:**
- Modify: `micromouse_gazebo/micromouse_gazebo/world.py`
- Test: `micromouse_gazebo/test/test_world.py`, `micromouse_bringup/test/test_sim_smoke.py`, `micromouse_bringup/test/test_driving.py` (comments only)

- [ ] **Step 1: Failing test** in `test_world.py`: the collision of the model `ground` is a box, and its top (z of the pose plus half the height) is at 0. It fails now, because the shape is a plane.
- [ ] **Step 2: The box** in `WORLD`: the collision `ground` gets `<pose>0 0 -0.05 0 0 0</pose>` and `<box><size>10 10 0.1</size></box>`. The visual stays. A comment above `WORLD`, next to the others, says why: on a plane the bullet detector places the contacts of the wheels up to 0.06 mm wrong, and the wheels slipped up to 1.5 % in some simulations.
- [ ] **Step 3: The smoke test.** The upper bound of odometry / truth becomes 1.025. The comments above both bounds say what was measured: 1.0216 with the wheel error; a plane as floor gave up to 1.028. Run it with the box (passes). Then show the bound failing against a deliberate break of your choice that makes the wheels count more, such as a larger `wheel_radius_error` in the installed copy or an overlay, and restore it.
- [ ] **Step 4: Comments in `test_driving.py`.** The four lines about T-020 and the 3.1 % go. "about 24 mm without it" becomes "about 18 mm without it". Add that `half` was 9 mm off without it, and up to 5 mm with it. The limits do not change.
- [ ] **Step 5:** Tests of `micromouse_gazebo`, the smoke test and `test_driving.py` pass, `ament_flake8` is clean; commit `fix: the floor is a box, so the wheels grip the same in every run (T-020)`.

### Task 2: Texts

**Files:**
- Modify: `README.md`, `docs/guide/{staying-centred,add-a-robot,flood-fill}.md`

- [ ] **Step 1: `staying-centred.md`.** Under "What is left", the two last sentences (in some simulations about 3 %; why is not known) go. In "What goes wrong", keep the sentence that slipping wheels count too much: it is true for real mice and against a wall. The worst errors come from the runs below, and "3 to 3.5 mm shorter with every such cell" is checked against the table under "Per cell" below.
- [ ] **Step 2: `add-a-robot.md`.** The same worst errors. The hint to run the test again no longer says that the wheels may slip more than usual; the pause of `motion` stays as the reason.
- [ ] **Step 3: `README.md` and `flood-fill.md`.** The sample output of the README comes from the `classic` `flood_fill` run below; the table "In Gazebo" of `flood-fill.md` from all four.
- [ ] **Step 4:** `python3 scripts/check_ledger.py` passes, links work; commit `docs: numbers with the new floor (T-020)`.

## Runs for Task 2 (2026-12-27)

Complete runs on `simple` with the box, without windows, two at a time. Simulated seconds; distance to the middle of the cell when `/walls` was sent.

| Robot | Algorithm | Search | Speed run | Cells visited | Path | Worst place |
|---|---|---|---|---|---|---|
| `classic` | `flood_fill` | 52.30 | 30.20 | 37 | 22 | 9.9 mm |
| `classic` | `wall_follower` | 95.08 | none | 45 | 56 | 9.6 mm |
| `half` | `flood_fill` | 45.52 | 25.92 | 37 | 22 | 5.6 mm |
| `half` | `flood_fill` | 44.72 | 25.88 | 37 | 22 | 6.1 mm |
| `half` | `wall_follower` | 81.04 | none | 45 | 56 | 5.7 mm |

All ended with `FINISHED`. One more run of `classic` with `flood_fill` was cut off after 72 stops by the time limit of the measuring script; its worst place was 11.8 mm. So the worst of three runs per robot on `simple` is 11.8 mm for `classic` and 6.1 mm for `half`. `flood-fill.md` takes the first `half` run.

**Per cell.** Between two stops where nothing corrected the distance, `classic` ended 3.1 to 4.2 mm shorter (12 pairs of stops on `tiny` and `island`). 2 % of a cell is 3.6 mm.
