# Project Plan

LabRat simulates micromouse robots: they explore an unknown maze, find the goal, return and race. The owner wants to learn about micromouse, about ROS 2 and about working with Claude, and to have a polished project to show.

The design of v0.1 is approved: [[2026-12-26-labrat-design]]. Its implementation plan, the phases and the full code map come with T-004 in [[Ledger]].

## Code map

```
LabRat/                 cloned into ~/ros2_ws/src
  .claude/              agents, skills, guard hook
  .github/              CI, dependabot
  docs/                 this vault
  scripts/verify.py     every gate; CI runs the same script
  scripts/check_ledger.py
```
