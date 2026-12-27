# T-015 Correct the driven distance at the ends of side walls: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** No move on `simple` or `island` ends more than 15 mm from the middle of its cell, and a turn after a long straight is tested in Gazebo.

**Architecture:** Side walls can begin and end only at the borders between cells. When a side beam changes between "wall" and "no wall" from one scan to the next, `motion` knows where along the corridor it must be, and moves its pose there. The geometry is plain functions in `sensing.py`; `Drive` in `motion.py` remembers the last scan of the move.

**Tech Stack:** ROS 2 Lyrical, `rclpy`, Gazebo 10, pytest, launch_testing.

**Spec:** [[2026-12-26-labrat-design]] (`motion` keeps the robot centred and corrects its position with walls); the ledger line of T-015 and the numbers in the session note 2026-12-27.

## Measured with a prototype (2026-12-27)

- Raw scans against the true pose, 18 edges on both mazes: a side beam sees a wall from about 16 mm before the cell border to about 16 mm behind it, not 6 mm (half a wall thickness). Both kinds of edge, both beams, spread 2 mm. So Gazebo's CPU lidar sees a wall 10 mm past its end. This is a number of the sensor, so it goes into the robot file.
- Complete runs with `flood_fill`: without the correction up to 17.1 mm on `island` (T-010 saw 30.1 mm); with it at most 9.6 mm on `simple` (82 moves) and 8.9 mm on `island` (51 moves).

## Global Constraints

- `motion` must not subscribe to `/ground_truth` or know the maze. Its only maze facts are the start cell and heading.
- `/scan` has 5 ranges from right to left: index 0 is -90 degrees, 2 ahead, 4 is +90. The sensor sits `lidar_x` ahead of the axle; `base_link` is the axle. Yaw is counter-clockwise positive.
- Sizes and calibration numbers come from the robot file, never from code. Metres, radians, seconds.
- Style: `ament_flake8`, 99 columns, single quotes, plain names, short functions, a comment where the reason is not obvious.
- Tests that start Gazebo live in `micromouse_bringup/test`, with their own `GZ_PARTITION` and `ROS_DOMAIN_ID`. Every wait has a limit.
- Run `colcon` from `~/ros2_ws` with `--base-paths src/LabRat`, one build at a time.
- Every new check is shown failing once against a deliberate break, then restored.

## Review Focus

1. After a turn the left beam looks at another wall than before: a change across a turn is not an edge. Every move starts without a last scan.
2. The mouse points a little to the side: the right beam then meets the wall further ahead, the left one further back. Without that term 3 degrees are 4 mm.
3. A post alone (a wall that only touches the corridor with its end) begins and ends within a few scans: both edges are right.
4. A border passed on both sides in one scan gives two readings: the pose moves by their mean, not twice.

---

### Task 1: The correction, and a Gazebo test with long straights

**Files:**
- Modify: `micromouse_control/micromouse_control/{sensing,pose,motion}.py`, `micromouse_description/config/classic.yaml`, `micromouse_bringup/test/test_driving.py`
- Test: `micromouse_control/test/{test_sensing,test_pose,test_motion}.py`

**Interfaces (produces):**
- `sensing.py`:
  - `side_walls(ranges, cell_size, wall_thickness) -> dict[int, bool]`: for `RIGHT` and `LEFT`, whether the beam meets a side wall of this corridor (same limit as `walls_from_scan`).
  - `side_beam_place(index, yaw_error, cell_size, wall_thickness, lidar_x) -> float`: how far ahead of the axle, along the corridor, that beam meets the wall; `yaw_error` is positive when the mouse points left of the corridor: `lidar_x * cos(yaw_error) ± side * sin(yaw_error)`, plus for `RIGHT`, minus for `LEFT`, `side` being the distance from the centre line to the wall.
  - `edge_error(place, begins, cell_size, reach) -> float`: how far `place`, measured along the corridor from the middle of any cell, is past the nearest place where a wall is first seen (`begins`) or last seen. Those are `reach` before and `reach` behind each border: `math.remainder(place - (cell_size / 2 ∓ reach), cell_size)`.
- `Pose.move_along(heading, distance)`: shifts the pose along a heading; `correct_front` uses it.
- New `motion` parameter `wall_end_reach` (m), in `classic.yaml` under `motion:` with 0.010 and a comment: how far past the end of a wall the side beams still see it, measured in Gazebo. `reach` above is `wall_thickness / 2 + wall_end_reach`.

**Decisions [call]:**
- The edge lies halfway between the two scans, so the place is the mean of the beam's place in both. An edge is fully trusted (no trust factor): its error is a few mm and does not add up.
- `Drive` holds the last scan of the move: per beam `(wall, place)`, empty at the start. The place is relative to the target, which is the middle of a cell.
- `_correct_pose` calls the new method after `correct_side`. Edges are used at any yaw error, because `side_beam_place` allows for it.
- No correction for the time between `/odom` and `/scan`: the measured result does not need it.

- [ ] **Step 1: Failing tests for the functions.** In `test_sensing.py`:

```python
def test_side_walls_right_only():
    assert side_walls([0.084, INF, INF, INF, 0.264], *SIZES) == {RIGHT: True, LEFT: False}

@pytest.mark.parametrize('index, place', [(RIGHT, 0.053162), (LEFT, 0.036389)])
def test_pointing_left_the_right_beam_meets_the_wall_further_ahead(index, place):
    # 0.1 rad: 0.045 * cos + and - 0.084 * sin
    assert side_beam_place(index, 0.1, *SIZES, 0.045) == pytest.approx(place, abs=1e-5)

@pytest.mark.parametrize('begins, edge', [(True, 0.074), (False, 0.106)])
@pytest.mark.parametrize('cells', [-3, 0, 2])
def test_edge_error_is_how_far_the_place_is_past_the_edge(begins, edge, cells):
    # The border is 0.09 from the middle of a cell, and a wall is seen 0.016 around it.
    place = edge + cells * 0.18 + 0.005
    assert edge_error(place, begins, 0.18, 0.016) == pytest.approx(0.005)
```

  In `test_pose.py`: `move_along` by 0.01 for each heading changes `to_go(...)[0]` by -0.01 and `[1]` by 0.
- [ ] **Step 2:** They fail on the import. Implement; they pass.
- [ ] **Step 3: Failing node tests** in `test_motion.py`. Give `FakeRobot` an odometry scale (the wheels count `odom_scale` times the true distance, default 1.0) and a corridor whose side ranges come from the true `y`: right wall seen or not by the place of the sensor (`y + lidar_x`), changing at the seen edges (border ∓ 0.016), nothing ahead, left always open.
  - With `odom_scale` 1.05 and a right wall beside every second cell, a move of 6 cells north ends within 8 mm of the true centre. Without the correction it is about 50 mm short.
  - Two moves with a turn between them, where the wall state of a beam differs before and after the turn, and `odom_scale` 1.0: the mouse still ends within 4 mm of the centre (Review Focus 1).
- [ ] **Step 4:** Implement in `motion.py` and `classic.yaml`; the package tests pass. Show the tests failing: the correction switched off (first), the last scan kept from the move before (second).
- [ ] **Step 5: Gazebo.** `test_driving.py` runs for two routes with `launch_testing.parametrize`: the present one on `tiny`, and one on `island` whose long straights end with no wall ahead and are followed by a turn into a side passage. Route on `island`, from the start cell `(0, 0)` facing north: single cells `N N E N W N E N N N E`, then `S` 5 cells fast to `(2, 2)`, `E` 1, `W` 1, `S` 2 to `(2, 0)`, `N` 5 cells not fast to `(2, 5)`, `E` 1. On `island` the mouse must end within 12 mm everywhere (0.012, `PLACE_LIMIT` stays 0.015 for `tiny`); 9 mm was the worst with the correction, 17 mm without. Each route has its own `GZ_PARTITION`, and `test_no_process_is_left` checks its own. Print the errors as today.
- [ ] **Step 6:** Show the `island` route failing with the correction switched off, restore, then run it 3 times; all pass. Quote the largest error of each run.
- [ ] **Step 7:** `ament_flake8` is clean; commit.

## After Task 1 (orchestrator)

- Complete runs, true error at the end of every move: `simple` and `island` with `flood_fill`, `simple` and `island` with `wall_follower` (on `island` until its time limit or at least 100 moves). None above 15 mm. The table goes to the session note.
- `python3 scripts/verify.py`.
