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

## Next
- [ ] T-004 Plan v0.1 from the approved design and add its tasks here. #agent #phase/0
- [ ] T-005 Add the colcon build and test gates to `scripts/verify.py` and the build dependencies to CI, together with the first package #agent #phase/1

### Later versions
- [ ] T-006 Docker image so others can run LabRat without installing ROS 2. Done when: one documented command shows a run on Linux and in WSL2. Needs v0.1 #blocked by the v0.1 release #agent #phase/later

## Done
- [x] T-003 Approve the design of v0.1; ticked on the branch of T-002 #me #phase/0 ✅ 2026-12-26 [PR #2](https://github.com/MaciejSulewski/LabRat/pull/2)
- [x] T-002 Write the design of v0.1. Done when: it is merged, after T-003 #agent #phase/0 ✅ 2026-12-26 [PR #2](https://github.com/MaciejSulewski/LabRat/pull/2)
- [x] T-001 Project setup: rules, agents, skills, guard hook, ledger, verify, CI. Done when: `verify` and CI pass #agent #phase/0 ✅ 2026-12-26 [PR #1](https://github.com/MaciejSulewski/LabRat/pull/1)
