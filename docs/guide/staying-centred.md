# How the mouse stays centred

This page answers: how does the mouse know where it is, when its wheels and sensors are not exact?

An algorithm says "one cell north". The `motion` node has to make that true, to within about a centimetre, again and again. If the errors added up, the mouse would soon hit a wall.

## What goes wrong

- **The wheels count too much.** Adding up the turning of the wheels to get a distance is called *odometry*. In LabRat it is wrong on purpose: the wheels are taken to be 2 % larger than they are (`wheel_radius_error` in the robot file). Wheels that slip also count distance that was not driven. So the mouse believes it is further than it is, and stops short.
- **The gyroscope is noisy.** It measures how fast the mouse turns, and `motion` adds that up to get the direction. Small errors add up with it.

`motion` takes the distance from the wheels and the direction from the gyroscope, and then corrects both with something that does not drift: the walls. It knows the size of a cell and the thickness of a wall, so it knows where walls must be.

## Three corrections

**Side walls: sideways place and direction.** In the middle of a `classic` cell a side wall is 84 mm away: (180 - 12) / 2. If the right beam reads 80 mm, the mouse is about 4 mm too far to the right. If it keeps coming out further to one side than expected, it is not pointing quite where it thinks. Each scan corrects a part of the difference, so that noise is evened out.

**A wall ahead: the distance.** The front beam tells how far it still is to the middle of the last cell before the wall. This, too, is believed a part at a time.

**The ends of side walls: the distance too.** On a long straight there may be no wall ahead for many cells. But side walls begin and end only at the borders between cells. When a side beam changes from "no wall" to "wall" or back, that beam is close to a border, at a known distance from it.

## The end of a wall

Here the mouse drives to the right and its side beam looks up. The numbers are millimetres from the middle of the cell, for `classic`:

```
                        border between two cells
                                  |
  a wall begins:              [===================
                        :     84
                       74 first seen

  a wall ends:     ===================]
                                     96        :
                                               106 last seen

  0                               90
  middle of the cell
```

The border is at 90. A wall reaches 6 mm past it, half its thickness. But the beam already sees the wall 10 mm before that, and still sees it 10 mm behind its end. This 10 mm is `wall_end_reach` in the robot file. It is not a rule of the contest and not a fact about real sensors: it is how Gazebo's CPU lidar (the simulated distance sensor) behaves here, and we measured it.

Together that is a *reach* of 6 + 10 = 16 mm around the border. For `half`, with its thinner walls, it is 3 + 10 = 13 mm. The function `edge_error` in [sensing.py](../../micromouse_control/micromouse_control/sensing.py) uses it:

```
edge  = cell_size / 2 - reach     if a wall begins      90 - 16 =  74 mm
edge  = cell_size / 2 + reach     if a wall ends        90 + 16 = 106 mm
error = place - edge, less whole cells, so that it is at most half a cell
```

**Example.** `classic` searches at 0.25 m/s and gets 50 scans a second, so it drives almost 5 mm between two scans. In one scan the right beam still sees a wall, and `motion` believes that the beam is 108.5 mm past the middle of the cell. In the next scan it sees none, at 113.5 mm. The beam lost the wall somewhere between them, so `motion` takes the middle:

```
place = (108.5 + 113.5) / 2 = 111 mm
error = 111 - 106 = +5 mm
```

The mouse believes that it is 5 mm further than it is. `motion` moves its position back by 5 mm, all at once. If both side beams give an error in the same scan, it uses their mean. If the beam moved more than a twelfth of a cell between the two scans (15 mm for `classic`), because the computer held `motion` up, the end of the wall is not used: it could be anywhere in between.

The beam is not where the mouse is. The sensor sits 45 mm ahead of the wheel axle (`lidar_x`), and if the mouse points a little to the side, one side beam meets the wall further ahead and the other further back. `side_beam_place` takes care of both.

## Back to the line

A corrected position does not move the mouse; it only tells `motion` where the mouse is. To bring it back to the line through the middle of the cells, `motion` points it a little towards that line while it drives. The further it is to the side, the more it points back: `steer_gain` in the robot file says how much, and 0.3 rad (17 degrees) is the most.

## What it brings

On long straights with no wall ahead, `classic` used to end up to 30 mm away from the middle of the cell. With all three corrections, the worst error was 13 mm for `classic` and 6 mm for `half`. That was one complete run on `simple` per robot and algorithm: a measurement, not a guarantee. Those runs are older than a change that makes every move end about 1.5 mm closer to the middle.

[test_driving.py](../../micromouse_bringup/test/test_driving.py) drives both robots through `tiny` and `island` and fails above these limits:

| Robot | No wall ahead | Wall ahead | Direction |
|---|---|---|---|
| `classic` | 15 mm | 7 mm | 5 degrees |
| `half` | 8 mm | 4 mm | 5 degrees |

**What is left.** Where a cell offers neither the end of a side wall nor a wall ahead, nothing corrects the distance. There `classic` loses roughly 3 mm per cell, until the next wall end or wall ahead, measured on the two routes of the driving test. In some simulations it is more, from start to end: with `half` the wheels then counted about 3 % too much instead of 2 %. Why is not known.

**A late stop.** If the computer holds `motion` up just before the end of a move, the wheels keep turning and the mouse drives past the middle. `motion` then uses only the newest scan and drives slowly back. If for 3 simulated seconds (`stuck_time` in the robot file) it gets no nearer to the middle than it already was, the move fails. A pause of 0.35 s put in on purpose sent `half` 17 to 25 mm too far; with the driving back it stopped within 3 mm along the corridor.

## And real mice?

Real mice have used their side sensors in the same way. The author of [Micromouse Online](https://micromouseonline.com/2011/05/29/wall-sensor-alignment-error/) describes two mice, Decimus 1 and 2, that found the ends of walls with them to correct the forward distance. The weak point: a sensor that looks straight to the side sees the edge late, too late to line up for a turn, so the author moved to the diagonal sensors for that. LabRat can live with it because it stops in the middle of a cell before every turn. It has two diagonal beams, but does not use them.

Next: [Add an algorithm](add-an-algorithm.md).
