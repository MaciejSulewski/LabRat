# Ledger

Rules:
- One task per line: `- [ ] T-NNN description #me|#agent #phase/N`.
- IDs never change or get reused.
- Done means `[x]` + `✅ YYYY-MM-DD` + a link to the PR or session note.
- Blocked means `#blocked` + the reason.
- A task is ticked on its own branch before its PR merges. A task that needs more PRs names each merged PR on its open line.
- Every task that adds guide text gets a matching `#me` review task.
- A cancelled task is ticked with `Cancelled YYYY-MM-DD` and a reason instead of `✅`.
- `python3 scripts/check_ledger.py` checks the format, ids and placement; `--prs` also flags a merged task branch whose open task does not name the PR.

## Now
(max 3 open tasks)
- [ ] T-013 Review the guide and README from T-012, with the changes of T-016 to T-021: can you explain every part? #me #phase/3

## Next
- [ ] T-014 Release v0.1 with a recording of a run. Done when: the tag and the GitHub release exist, after the owner's OK. #blocked by T-013 #agent #phase/3

### Later versions
- [ ] T-006 Docker image so others can run LabRat without installing ROS 2. Done when: one documented command shows a run on Linux and in WSL2. Needs v0.1 #blocked by the v0.1 release #agent #phase/later

## Done
- [x] T-023 The Ctrl+C test of `navigator` has a running clock: without `/clock` a late discovery of `/move` meant no goal at all. Reproduced with a late server; the one failed run left no proof it was this. 0 failures in 40 runs #agent #phase/3 ✅ 2026-12-27 [PR #34](https://github.com/MaciejSulewski/LabRat/pull/34)
- [x] T-022 CI is short for a change in `docs/` only: the `build` job then runs the ledger check alone #agent #phase/3 ✅ 2026-12-27 [PR #32](https://github.com/MaciejSulewski/LabRat/pull/32)
- [x] T-021 A run is easy to watch: the Gazebo camera looks at the maze at an angle and is fitted to it, walls are white with a red top, the mouse is blue with orange wheels, RViz marks where the lidar hits #agent #phase/3 ✅ 2026-12-27 [PR #30](https://github.com/MaciejSulewski/LabRat/pull/30)
- [x] T-020 The wheels grip the same in every simulation. The floor was a plane, on which the bullet detector placed the contacts of the wheels up to 0.06 mm wrong; it is a box now. Strong slip in 0 of 32 simulations, 7 of 32 with the plane #agent #phase/3 ✅ 2026-12-27 [PR #28](https://github.com/MaciejSulewski/LabRat/pull/28)
- [x] T-019 Every review remark left open is fixed, or closed with a reason in the table of [[2026-12-27-t-019-review-remarks-plan]]; the end-to-end test now runs both robots #agent #phase/3 ✅ 2026-12-27 [PR #26](https://github.com/MaciejSulewski/LabRat/pull/26)
- [x] T-016 The Gazebo window ends with the launch, also when a node dies; tested off-screen, and tried once with both real windows #agent #phase/3 ✅ 2026-12-27 [PR #25](https://github.com/MaciejSulewski/LabRat/pull/25)
- [x] T-017 A mouse that drove past the middle of the cell comes back, or the move fails; with a pause of 0.35 s before the end of every move `half` stopped within 2.4 mm along the corridor instead of 17 to 25 mm too far #agent #phase/3 ✅ 2026-12-27 [PR #24](https://github.com/MaciejSulewski/LabRat/pull/24)
- [x] T-018 `half` drives with a clear margin: `motion` stops at the middle of the cell instead of 2 mm before it; ten rounds stayed below 6.3 mm. The limit went to 7 mm and, in T-017, after 7.0 mm in its gates, back to 8 mm #agent #phase/3 ✅ 2026-12-27 [PR #23](https://github.com/MaciejSulewski/LabRat/pull/23)
- [x] T-012 README and guide: a quick start that was followed from a fresh clone, and seven pages in `docs/guide/`; the windows were not tried for it #agent #phase/3 ✅ 2026-12-27 [PR #20](https://github.com/MaciejSulewski/LabRat/pull/20)
- [x] T-011 The `half` robot; both robots finish `simple` with both algorithms, `half` within 6 mm of each centre and `classic` within 14 mm #agent #phase/3 ✅ 2026-12-27 [PR #19](https://github.com/MaciejSulewski/LabRat/pull/19)
- [x] T-015 Correct the driven distance where a side wall begins or ends; the worst of 351 moves on `simple` and `island` ended 10.6 mm off, and a turn after a long straight is tested #agent #phase/3 ✅ 2026-12-27 [PR #18](https://github.com/MaciejSulewski/LabRat/pull/18)
- [x] T-010 `navigator`, `referee`, RViz and the end-to-end test; the classic robot searches, returns and does a speed run on `tiny` and `simple` #agent #phase/2 ✅ 2026-12-27 [PR #16](https://github.com/MaciejSulewski/LabRat/pull/16)
- [x] T-009 `Move` action, `Walls` message and the `motion` node; the classic robot drives through `tiny` within 12 mm of each centre #agent #phase/2 ✅ 2026-12-26 [PR #14](https://github.com/MaciejSulewski/LabRat/pull/14)
- [x] T-008 World generator, `classic` robot, bridge and launch files; a headless simulation runs in `verify` and in CI #agent #phase/2 ✅ 2026-12-26 [PR #10](https://github.com/MaciejSulewski/LabRat/pull/10)
- [x] T-007 Flood fill, wall follower, `Mission` and the offline `solve` command; only the wall follower on `island` does not finish #agent #phase/1 ✅ 2026-12-26 [PR #8](https://github.com/MaciejSulewski/LabRat/pull/8)
- [x] T-005 `micromouse_core` with the maze model and `tiny`, `simple`, `island`; `verify` and CI now build and test the packages #agent #phase/1 ✅ 2026-12-26 [PR #6](https://github.com/MaciejSulewski/LabRat/pull/6)
- [x] T-004 Plan v0.1 from the approved design: [[2026-12-26-labrat-v01-plan]], tasks T-005 and T-007 to T-014, [[ADR-002 CPU lidar]] #agent #phase/0 ✅ 2026-12-26 [PR #5](https://github.com/MaciejSulewski/LabRat/pull/5)
- [x] T-003 Approve the design of v0.1; ticked on the branch of T-002 #me #phase/0 ✅ 2026-12-26 [PR #2](https://github.com/MaciejSulewski/LabRat/pull/2)
- [x] T-002 Write the design of v0.1. Done when: it is merged, after T-003 #agent #phase/0 ✅ 2026-12-26 [PR #2](https://github.com/MaciejSulewski/LabRat/pull/2)
- [x] T-001 Project setup: rules, agents, skills, guard hook, ledger, verify, CI. Done when: `verify` and CI pass #agent #phase/0 ✅ 2026-12-26 [PR #1](https://github.com/MaciejSulewski/LabRat/pull/1)
