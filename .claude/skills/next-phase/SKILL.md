---
name: next-phase
description: Run the next LabRat ledger tasks end to end (plan, implement, review, gates, PR, merge, session note). Use when the user says "/next-phase", "continue the project", "next tasks" or names T-ids to build. Optional argument - T-ids or a phase to limit the run, plus any one-off constraints.
---

# Next phase

The loop every build session runs. The rules are in `CLAUDE.md`; this file is the order of steps. If the user's message adds constraints for this session, they win.

## 1. Orient (no edits yet)

1. Read `docs/Home.md`, `docs/plan/Ledger.md` and the newest `docs/sessions/*.md` (its Next, Deferred minors and Blockers).
2. `git status --short`, `git switch main && git pull --ff-only`. If the working copy has changes you did not make, stop and ask; never discard them.
3. `python3 scripts/check_ledger.py --prs`. If it fails, fix the ledger first (docs PR).
4. `gh pr list --state open` and `gh run list --branch main --limit 3`. A red main or an open PR of yours comes before new work.
5. Pick tasks: the argument's T-ids, otherwise the open `#agent` tasks in ledger order (Now, then Next). Skip `#me` and `#blocked`, and any task whose dependency is open. Tell the user in one line which tasks you will run.

## 2. Per task

1. **Branch** `feat|fix|docs/t-NNN-slug` off an up-to-date main (the `t-NNN` part lets `check_ledger.py --prs` find it).
2. **Decide the process** ([[ADR-001 Process]]): complex → `superpowers:brainstorming`, a short spec, then a plan. Simple → plan only. A task covered by an approved spec needs no new one. Mark design calls **[call]** and list them in the session note.
3. **Plan** with `superpowers:writing-plans` into `docs/superpowers/plans/YYYY-MM-DD-t-NNN-slug-plan.md`.
4. **Run** `superpowers:subagent-driven-development`; `task-brief` and `review-package` are in that skill's `scripts/` folder. Per plan task:
   - implementer: `subagent_type: implementer`. Brief = task brief path + global constraints + the commit trailer from the session's attribution reminder.
   - reviewer: `subagent_type: task-reviewer` with the brief, the report and the review package. For guide text also `subagent_type: content-reviewer`.
   - Critical or Important findings: one fix round, then a scoped re-review. Still open after that: stop and ask the user.
   - Minor findings: record them for the session note; do not fix unless trivial.
   - Check the trailer and staged files in the subagent's commits.
5. **Gates, yourself:** `source /opt/ros/lyrical/setup.bash && python3 scripts/verify.py` on the branch head. Quote its rows.
6. **PR:** push the branch, `gh pr create --body-file <file>` (what, why, links to spec and plan, the attribution footer). Post the review result with `gh pr comment <N> --body-file <file>`: each round, findings fixed, minors deferred.
7. **Ledger tick on the branch, before merging:** `[x]`, `✅ YYYY-MM-DD`, `[PR #N](url)`, a short outcome, moved to Done; commit `docs: tick T-NNN`, push.
8. **CI:** `gh pr checks <N> --watch --interval 30` in the background. If it prints "no checks reported", use `gh run watch <run-id> --exit-status`.
9. **Merge** under the merge rule in `CLAUDE.md`: `gh pr merge <N> --merge`. Then `git switch main && git pull --ff-only`.
10. **Explain** to the owner, in Polish and in a few lines, what was built, how it works and how to try it.

## 3. Between tasks

Re-read the ledger line of the next task. Keep going until the picked tasks are done, a `#me` task blocks the rest, or the user stops you.

## 4. End

Run the `session-wrap` skill. A session is not finished until its note is merged.
