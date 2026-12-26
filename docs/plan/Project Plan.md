# Project Plan

LabRat simulates micromouse robots: they explore an unknown maze, find the goal, return and race. The owner wants to learn about micromouse, about ROS 2 and about working with Claude, and to have a polished project to show.

The design is being written and needs the owner's approval (T-002 in [[Ledger]]). Phases and the code map are filled in from it.

## Code map

```
LabRat/                 cloned into ~/ros2_ws/src
  .claude/              agents, skills, guard hook
  .github/              CI, dependabot
  docs/                 this vault
  scripts/verify.py     every gate; CI runs the same script
  scripts/check_ledger.py
```
