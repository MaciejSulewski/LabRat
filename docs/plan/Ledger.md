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
- [ ] T-017 A mouse that drove past the middle of the cell comes back, or the move fails. Now `motion` reports success however far past it is: with a pause of 0.3 to 0.4 s put into the node just before the end, `half` stopped 15 to 31 mm too far. Probably the reason why `test_driving.py` failed once (23 mm, 2026-12-27). Done when: a fast test shows the overshoot corrected or reported #agent #phase/3
- [ ] T-013 Review the guide and README from T-012: can you explain every part? #me #phase/3

## Next
- [ ] T-019 Work through the review remarks left open: every "Deferred minors" list in [[2026-12-26]] and [[2026-12-27]], starting with a fast test that `motion` uses the `side_limit` of the robot file. The owner wants this in the next session. Done when: each remark is fixed, or closed with a reason in the session note. Added in [PR #22](https://github.com/MaciejSulewski/LabRat/pull/22), not started #agent #phase/3
- [ ] T-020 Find out why the wheels slip more in some simulations. In 2 of 12 the wheels counted 3.1 % too much instead of 1.8 % from start to end; there the mouse had settled 26 instead of 10 micrometres behind its start place before it moved. It costs `half` about 1.2 mm per cell; its worst stop in `test_driving.py` was 7.0 mm off instead of 5.0 mm. Done when: the cause is known and gone, or written down as a fact of the simulator #agent #phase/3
- [ ] T-016 The Gazebo window ends with the launch. Now it stays behind, busy, when the launch ends other than by Ctrl+C in its terminal, for example when a node dies. Done when: a test with `gui:=true` or an equal check shows no process left after a node dies. Needs T-010 #agent #phase/3
- [ ] T-014 Release v0.1 with a recording of a run. Done when: the tag and the GitHub release exist, after the owner's OK. #blocked by T-013 #agent #phase/3

### Later versions
- [ ] T-006 Docker image so others can run LabRat without installing ROS 2. Done when: one documented command shows a run on Linux and in WSL2. Needs v0.1 #blocked by the v0.1 release #agent #phase/later

## Done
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
