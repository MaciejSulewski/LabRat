---
name: session-wrap
description: Close a LabRat work session - ledger consistent with merged PRs, session note written, docs PR merged. Use at the end of every session, after /next-phase, or when the user says "wrap up", "end the session" or "update the session note".
---

# Session wrap

1. `git switch main && git pull --ff-only`, then `python3 scripts/check_ledger.py --prs`. Every merged task branch must be ticked, or named on its open line. Fix what it reports.
2. Branch `docs/session-YYYY-MM-DD` (add `-2` if one exists today).
3. Write or append `docs/sessions/YYYY-MM-DD.md` with these sections:
   - **Done:** per task, the PR link, what shipped, and the review rounds.
   - **Calls:** design calls made without asking, so the owner can overrule them.
   - **Important for the owner:** guide text added and its weakest claims, for the `#me` review tasks.
   - **Deferred minors:** per task, from the PR review comments.
   - **Process notes:** what went wrong in the workflow, so the rules can be fixed.
   - **Next:** the next `#agent` tasks in ledger order, and the `#me` tasks that block them.
   - **Blockers.**
4. Add new tasks to the ledger with fresh T-ids and a "done when". If the session changed a workflow rule, update `CLAUDE.md` or the skill, not only the note.
5. Fill the ledger's "Now" with what comes next: move open tasks up from "Next", in ledger order, until "Now" holds 3 or no unblocked task is left. Skip `#blocked` tasks; a task that needs another open task may only stand below it.
6. Run the ledger check, commit `docs: session note YYYY-MM-DD`, push, open the PR, wait for CI and merge it with a merge commit.
7. Tell the user in a few lines, in Polish: what merged, what is next, and which `#me` tasks wait on them.
