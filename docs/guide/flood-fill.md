# How flood fill works

This page answers: how does the mouse find the goal in a maze it does not know?

## The idea

Give every cell a number: how many cells is it from the goal? The goal gets 0, its open neighbours get 1, their open neighbours 2, and so on, like water that spreads from the goal. Then always drive to the neighbour with the smallest number. (Source for the numbering: [UCI IEEE, flood fill](https://ieee.ics.uci.edu/micromouse/floodfill.html).)

The mouse does not know all the walls. LabRat's `flood_fill` is an optimist: **a wall it has not seen counts as open.** In every cell it does the same three things:

1. Take in the walls the mouse sees here.
2. Count all the numbers again, from the goal outwards, through the walls known so far.
3. Go to the open neighbour with the smallest number.

If the optimism was wrong, the mouse meets a wall, the numbers change and it goes another way.

## An example

A maze of 3 x 3 cells, with the goal `G` in the top right corner. The mouse knows only the outer walls, so every inner side counts as open:

```
o---o---o---o
| 2   1   0 |   top row, the 0 is G
o   o   o   o
| 3   2   1 |
o   o   o   o
| 4   3   2 |
o---o---o---o
```

From the cell with the 1 in the top row, the goal looks one step away. But there are walls to the right of the two upper cells of the middle column. Once the mouse has seen both, the numbers are:

```
o---o---o---o
| 6   5 | 0 |
o   o   o   o
| 5   4 | 1 |
o   o   o   o
| 4   3   2 |
o---o---o---o
```

The upper middle cell went from 1 to 5: the way leads down, round the walls and up again. The mouse there now drives down through 4, 3, 2 and 1 to 0. The numbers of the bottom row did not change: from there a way of the same length leads along the bottom and up the right side.

These are the numbers of the test `test_flood_fill_distances_on_a_hand_made_maze` in [test_algorithms.py](../../micromouse_core/test/test_algorithms.py). The code is in [flood_fill.py](../../micromouse_core/micromouse_core/algorithms/flood_fill.py). RViz shows the numbers in the cells during a run.

**Ties.** If two neighbours have the same number, the mouse prefers straight on, then left, then right, then back. Going straight saves a turn.

## Return and speed run

On the way back the same algorithm runs with the start cell as its target. The mouse may take a new way and see more walls.

For the speed run the rule turns round: **a wall it has not seen now counts as a wall.** At full speed the mouse uses only passages it knows to be open. Straight cells in a row become one long move.

## Is that the shortest way?

It is the shortest way through the passages the mouse *knows*, counted in cells. A way of the same length, or even a longer one, with fewer turns could be quicker. The mouse's way also need not be the shortest of the whole maze. The mouse stops searching when it reaches the goal, and one search and one return usually do not visit every cell. A shorter way may lead through a cell it never saw, and nothing tells the mouse to go and look.

On the three mazes of LabRat the speed run does happen to take a shortest way. That is luck of the maze, not a promise of the method.

## Why not just follow a wall?

`wall_follower` keeps its left hand on the wall and needs no map. That works when the wall it follows leads into the goal. In `island` the walls around the goal are not connected to the outer wall. The mouse starts at the outer wall, follows it, and comes back to where it was. It never gets its hand on the walls of the goal, so it goes round for ever.

## Try it without Gazebo

`solve` runs an algorithm on a perfect grid, with exact walls and exact moves. It takes a second. In a new terminal, run `source ~/ros2_ws/install/setup.bash` first.

```bash
ros2 run micromouse_core solve --all
```

```
maze     algorithm      search moves cells visited  path length
island   flood_fill               18            22  18
island   wall_follower           256            55  did not finish
simple   flood_fill               30            37  22
simple   wall_follower            56            45  56
tiny     flood_fill               12            13  12
tiny     wall_follower            18            16  18
```

- **search moves:** cells driven until the goal was reached, or until `solve` gave up.
- **cells visited:** different cells the mouse was in during the whole run.
- **path length:** moves from cell to cell in the speed run, or in the search if there is no speed run.

On `simple`, flood fill needs 30 moves to find the goal, because its optimism leads it into detours, and then 22 in the speed run. `did not finish` means that `solve` gave up after 4 moves for every cell of the maze: 256 on 8 x 8.

To see one maze with the path drawn in it:

```bash
ros2 run micromouse_core solve --maze simple --algorithm flood_fill
```

## In Gazebo

The same runs on `simple` in Gazebo, without windows, one run each, in simulated seconds:

| Robot | Algorithm | Search | Speed run | Path (moves) |
|---|---|---|---|---|
| `classic` | `flood_fill` | 52.3 | 30.2 | 22 |
| `classic` | `wall_follower` | 95.1 | none | 56 |
| `half` | `flood_fill` | 45.5 | 25.9 | 22 |
| `half` | `wall_follower` | 81.0 | none | 56 |

Next: [How the mouse stays centred](staying-centred.md), because in Gazebo a move of one cell is not exact.
