# What is micromouse?

This page answers: what does a micromouse robot have to do, and how much of that does LabRat, a simulator, do as well?

## The contest

A micromouse is a small robot that has to find its own way through a maze and then drive it as fast as it can. Nobody steers it.

The classic maze is a square of 16 x 16 cells, and each cell is 18 cm wide. The mouse starts in a corner cell that has walls on three sides. The goal is the block of four cells in the middle. The mouse may know this much in advance, but not where the walls are: under the [UK rules](https://www-users.york.ac.uk/~mjf5/micro_mouse/Docs/Maze_Solver_Rules.pdf) nobody may enter information about the maze, and the [Japanese classic rules](https://ntf.or.jp/mouse/micromouse2016/kitei_classic_since2014-EN.html) forbid the operator to feed it to the mouse.

So the mouse works in two stages:

1. **Search.** It drives slowly, looks at the walls and builds a map, at least until it has found the goal. It may go on exploring after that: both the UK rules and the Japanese classic rules allow it.
2. **Speed run.** Back at the start, it drives to the goal again, this time fast and along a way it knows.

## How a run is timed

Under the UK rules, a run is timed from leaving the start cell to entering the goal. The way back to the start is not a run.

Searching costs a little too. The score is

```
score = run time + search time / 30 + penalty for touching the mouse
```

The search time here is everything from switching the mouse on to the start of that run. The rules give this example: a mouse has been in the maze for 4 minutes (240 s) and then does a run of 20 s. Its score is 20 + 240 / 30 = 28 s. A second in the run counts as much as 30 seconds of searching. So a longer search pays off if it makes the run even a little faster. All of it has to fit into 10 minutes.

Other contests score differently. Under the Japanese classic rules a mouse has up to 5 runs and the fastest one counts.

## The half-size contest

There is also a smaller class. In the [Japanese half-size rules](https://ntf.or.jp/mouse/micromouse2014/kitei_half_since2014-EN.html) a cell is 9 cm wide and the maze has up to 32 x 32 cells. The goal is not always in the middle: it is set for each contest.

LabRat has a robot for each class, `classic` and `half`.

## What LabRat does the same

- The mouse does not know the walls. It is told the size of the maze, its start cell and direction, and which cells are the goal. It has to sense everything else.
- It searches, drives back to the start and does a speed run. The way back is used to learn more walls.
- Times run from leaving the start cell to entering the goal.
- Cells and walls have the size of the contest maze that belongs to the robot.
- Sensors and wheels are not perfect. The distance sensor and the gyroscope, which measures how fast the mouse turns, are noisy, and the wheels are a little smaller than the mouse believes.

## What is simpler in LabRat

- **Small mazes.** `tiny` has 4 x 4 cells and a goal of one cell. `simple` and `island` have 8 x 8 cells and a goal of four. All three were made for LabRat and are not contest mazes. They do not follow every rule either: under the UK rules at least one wall must touch every corner point between cells outside the goal, and `simple` has two points without one.
- **The search stops at the goal.** After that LabRat's mouse only sees what lies on its way back. It does not explore on purpose, as a contest mouse may.
- **One speed run** instead of several attempts.
- **No score.** LabRat reports the search time and the speed run time. It adds no part of the search to the run, and there is no 10-minute rule. A run is stopped after 600 simulated seconds only so that it does not go on for ever.
- **Simple driving.** The mouse turns on the spot and stops after every move. In the search and on the way back a move is one cell. In the speed run it is a whole straight.
- **One distance sensor with five beams**: right, front right, front, front left and left. It stands in for the separate wall sensors of a real mouse, such as the side, diagonal and front sensors that the author of [Micromouse Online](https://micromouseonline.com/2011/05/29/wall-sensor-alignment-error/) describes. The driving code uses only three of the beams: right, front and left.

## Mazes and algorithms

An *algorithm* here is the part that decides which way to go next. LabRat has two:

- `flood_fill` keeps a map and does the whole mission.
- `wall_follower` keeps its left hand on the wall. It has no map to plan a speed run with, so its run ends at the goal. On `island` it never gets there, and [How flood fill works](flood-fill.md) shows why.

Next: [Architecture](architecture.md), the parts of LabRat and what each of them may know.
