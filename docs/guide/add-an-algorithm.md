# Add an algorithm

This page answers: how do I write my own way of solving the maze and watch it drive?

An algorithm is one Python file in [`micromouse_core/micromouse_core/algorithms/`](../../micromouse_core/micromouse_core/algorithms). Its file name is its name. There is no list to edit, and you need no ROS 2: the file never deals with sensors, wheels or metres.

## The function

The file needs one function:

```python
def next_heading(known, cell, heading, targets):
```

It returns the direction to drive next, a `Heading`, or `None` if there is no way.

| Argument | What it is |
|---|---|
| `known` | The map so far. `known.get(cell, side)` gives `Wall.OPEN`, `Wall.WALL` or `Wall.UNKNOWN`. `known.width` and `known.height` are the size |
| `cell` | Where the mouse is, as `(x, y)`: x counts to the east, y to the north, `(0, 0)` is the south-west corner |
| `heading` | Where it points: `Heading.N`, `E`, `S` or `W`. `heading.left()`, `.right()` and `.opposite()` give the other directions |
| `targets` | The set of cells to reach: the goal, or the start on the way back |

`neighbour(cell, side)` from `micromouse_core.maze` gives the next cell on that side.

`known` is the real map of the mission, not a copy. Only read it.

**When it is called.** In the search and on the way back, it is called once in every cell, after the walls of that cell are in the map. Before the speed run and after each of its moves, it is called again and again for the cells ahead, to plan the way to the goal. For that it gets a copy of the map in which every unknown wall is a wall, so the plan uses only known passages.

## Two optional extras

- `cell_values(known, targets)` returns a dictionary with a whole number per cell. The numbers must be whole and fit in 32 bits (int32), or the run ends with an error that names the algorithm. RViz shows the numbers in the cells. `flood_fill` shows its distances this way.
- `KEEPS_MAP = False` says that the algorithm plans nothing with the map. Its run ends at the goal, without a way back and a speed run. Without this line the mouse does the whole mission.

## A complete example

A mouse that keeps its right hand on the wall. Save this as `~/ros2_ws/src/LabRat/micromouse_core/micromouse_core/algorithms/right_hand.py`:

```python
"""Keep the right hand on the wall."""
from micromouse_core.known_maze import Wall

# It plans nothing, so the run ends at the goal.
KEEPS_MAP = False


def next_heading(known, cell, heading, targets):
    for side in (heading.right(), heading, heading.left(), heading.opposite()):
        if known.get(cell, side) != Wall.WALL:
            return side
    return None
```

Build the package again, because ROS 2 runs the installed copy and not your source file. Do this after every change:

```bash
cd ~/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --packages-select micromouse_core
source install/setup.bash
```

## Try it

First without Gazebo, on every maze:

```bash
ros2 run micromouse_core solve --all
```

The table now has three rows for it:

```
island   right_hand              256            55  did not finish
simple   right_hand               36            33  36
tiny     right_hand               12            13  12
```

Like the left hand, the right hand never reaches the goal of `island`. On `simple` it is quicker than the left hand (36 moves against 56), which is only luck of the maze.

Then in Gazebo:

```bash
ros2 launch micromouse_bringup sim.launch.py maze:=tiny algorithm:=right_hand
```

Add `gui:=false rviz:=false` to run it without windows. The result appears in the terminal, with `right_hand` as the algorithm, 13 cells visited and a path of 12 moves.

## Errors you may meet

An error in an algorithm ends the program at once, so that you see it. In `solve` you get the Python traceback. In Gazebo `navigator` prints it, and the whole launch ends. The last line of the traceback tells what was wrong:

- `algorithm "right_hand" returned W into a known wall at (0, 0)`: check `known.get(cell, side)` before you return a side.
- `algorithm "right_hand" failed: ZeroDivisionError('division by zero')`: your code raised this exception. Its own traceback stands further up.
- `algorithm "right_hand" returned 0, which is not a Heading`: return `Heading.N`, not its number.
- `algorithm "right_hand" failed: TypeError("'float' object cannot be interpreted as an integer")`: a number from `cell_values` is not whole. `solve` does not call `cell_values`, so you see this only in Gazebo.
- `algorithm "right_hand" failed: OverflowError('a number does not fit in int32')`: a number from `cell_values` does not fit into 32 bits. You see this only in Gazebo too. Leave a cell out instead of giving it a huge number. Do not use -1 either: it means "no number".

If the algorithm returns `None`, the run ends as `NO_ROUTE`.

## Keep it or remove it

To keep it, run the tests:

```bash
cd ~/ros2_ws
python3 -m pytest -q src/LabRat/micromouse_core/test src/LabRat/micromouse_bringup/test/test_options.py
```

Three of them fail until you add the new name: they compare the list of algorithms, or of the ones that fail on `island`. They are in `test_algorithms.py`, `test_solve.py` and `test_options.py`. A fourth is in `test_launch.py`, next to `test_options.py`; that file also starts Gazebo.

To remove it, delete the installed copies too. A new build does not do that:

```bash
cd ~/ros2_ws
find src/LabRat build install -name right_hand.py -delete
```

Next: [Add a robot](add-a-robot.md).
