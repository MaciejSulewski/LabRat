# Add a robot

This page answers: how do I put a mouse of my own size into the simulation?

A robot is one file of numbers in [`micromouse_description/config/`](../../micromouse_description/config). The file name is the name of the robot. The model, the world and the nodes take their numbers from it, so there is no code to change. All robots share one shape: a box with two wheels, a support at the back and one distance sensor.

## Start from a copy

```bash
cd ~/ros2_ws/src/LabRat/micromouse_description/config
cp classic.yaml mine.yaml
```

Change the numbers, then build and run:

```bash
cd ~/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --packages-select micromouse_description
source install/setup.bash
ros2 launch micromouse_bringup sim.launch.py maze:=tiny robot:=mine
```

Lengths are in metres, times in seconds, angles in radians. Write every number with a decimal point: `3.0`, not `3`. With a whole number a node may refuse to start.

## What the numbers describe

**The maze** (under `robot:`): `cell_size`, `wall_thickness`, `wall_height`. They belong to the robot, so a robot always gets a maze of its size.

**The body** (under `robot:`): `body_length`, `body_width`, `wheel_radius`, and `lidar_x`, how far the distance sensor sits ahead of the wheel axle. The rest of the model follows from these, including the mass and the distance between the wheels.

**The errors** (under `robot:`): `wheel_radius_error`, `lidar_noise`, `gyro_noise`.

**The driving** (under `motion:`): speeds, acceleration and how hard the mouse steers. [`classic.yaml`](../../micromouse_description/config/classic.yaml) explains each one.

## Does it have room to turn?

The mouse turns on the spot, around the middle between its wheels, which is also the middle of its body. Its corners swing round in a circle. `body_width` is measured over the wheels, and the box between them is narrower, so the corners stay inside a circle whose radius is half the diagonal of `body_length` and `body_width`. To be safe, that must be less than half the width of the passage between two walls:

```
half the diagonal = square root of (body_length² + body_width²) / 2
half the passage  = (cell_size - wall_thickness) / 2
```

| Robot | Half the diagonal | Half the passage | Room left, at least |
|---|---|---|---|
| `classic` | 64 mm | 84 mm | 20 mm |
| `half` | 32 mm | 42 mm | 10 mm |

The room left must cover the error of the position too. It was at most 11.7 mm for `classic` and 5.3 mm for `half` in one complete run on `simple` per algorithm, but single moves can be further off, see [How the mouse stays centred](staying-centred.md).

## Which numbers to measure or tune

This is how `half` was made from `classic`:

- **Sizes: halved.** Cell, walls, body, wheels, `lidar_x` and also `lidar_noise`. The sizes of its maze come from the [half-size rules](https://ntf.or.jp/mouse/micromouse2014/kitei_half_since2014-EN.html). `wheel_radius_error` is a share and `gyro_noise` is about turning, so both stayed.
- **Speeds: lower, but not halved.** `search_speed` 0.15 instead of 0.25, `fast_speed` 0.3 instead of 0.5, `acceleration` 0.4 instead of 0.5. Above 4 cells per second or so (0.75 m/s with the cell of `classic`), the mouse drives more than a twelfth of a cell between two scans (50 a second), and `motion` no longer uses the ends of walls.
- **`turn_speed`, `turn_gain` and `stuck_time`: the same.** A turn is the same angle for a small mouse.
- **`steer_gain`: doubled**, from 10 to 20. It says how far to point back to the centre line for each metre beside it. For `half` a metre is twice as many cells.
- **`side_limit`: halved**, from 5 mm to 2.5 mm. It is the most by which one reading of a side wall may differ from what `motion` expects. A beam that meets the end of a wall reads too much, and this limit holds such a reading back. With the 5 mm of `classic`, `half` was pushed too far aside.
- **`wall_end_reach`: the same 10 mm.** It says how far past the end of a wall the side beams still see it. We measured it for both robots and got the same number: it belongs to the simulated sensor, not to the size of the mouse. All robots use that sensor, so keep it.

## Test how it drives

[`test_driving.py`](../../micromouse_bringup/test/test_driving.py) drives each robot through `tiny` and `island` and measures after every move how far it is from the middle of the cell. Add your robot in two places:

```python
PLACE_LIMITS = {'classic': (0.015, 0.007), 'half': (0.008, 0.004), 'mine': (0.015, 0.007)}
```

These are the largest errors allowed in metres: with no wall ahead, and with one. For another size, start from limits scaled with the cell: those of `half` are about half of those of `classic`. Then two lines in the list of runs, under `@launch_testing.parametrize`:

```python
    ('tiny', TINY, 'mine'), ('island', ISLAND, 'mine'),
```

Run it. It takes a few minutes and opens no windows:

```bash
cd ~/ros2_ws
python3 -m pytest -s src/LabRat/micromouse_bringup/test/test_driving.py
```

It prints the error of every move, and a line such as `largest on tiny with mine: 7.7 mm, 1.10 degrees` for each route. If a limit is broken or a move fails, run the test again first, as the computer may have held `motion` up, or the wheels may have slipped more than usual; see "A late stop" and "What is left" in [How the mouse stays centred](staying-centred.md). If it comes back:

- The mouse swings from side to side or drifts to one side: look at `steer_gain` and `side_limit`.
- It stops short or too far: look at the speeds and `acceleration`.
- It gets stuck in a turn: check the room to turn.

Then watch a whole run with `maze:=simple`. To remove a robot, delete its file in `micromouse_description/config/`, and the installed copy in `~/ros2_ws/install/micromouse_description/share/micromouse_description/config/`. Take its lines out of `test_driving.py` as well.

Next: [Troubleshooting](troubleshooting.md).
