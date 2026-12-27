# CLAUDE.md

Rules for Claude Code in this repository. Project description, design and status live in `docs/` (an Obsidian vault), not here.

## Where to find things

- `docs/Home.md`: vault entry point. `docs/plan/Project Plan.md`: scope, code map, phases. `docs/plan/Ledger.md`: tasks and status.
- `docs/decisions/ADR-NNN *.md`: one note per decision. `docs/sessions/YYYY-MM-DD.md`: session logs. `docs/sources.md`: public sources.
- `docs/superpowers/specs/` and `plans/`: designs and implementation plans.
- `.claude/skills/`: `next-phase` (the build loop), `session-wrap` (end of session). `.claude/agents/`: `implementer`, `task-reviewer`, `content-reviewer`.

## Session

- Start Claude Code in this repository's root (`~/ros2_ws/src/LabRat`), otherwise the agents, skills and guard hook are not loaded.
- Start of every session: invoke `superpowers:using-superpowers`. A build session is `/next-phase` (optionally with T-ids). End: `/session-wrap`. A session is not done until its note is merged.
- Talk to the owner in Polish. Code, docs, commits and PRs are in English.
- Ledger line format: `- [ ] T-NNN description #me|#agent #phase/N`. IDs are never reused. Done = `[x]` + `✅ YYYY-MM-DD` + link to the PR or session note, ticked on the task's branch before merging. Blocked = `#blocked` + reason. `scripts/check_ledger.py` enforces the format.
- `#me` tasks are the owner's, not yours. Every task that adds guide text gets a matching `#me` review task.
- New decisions go in a new `docs/decisions/ADR-NNN *.md`. Use Obsidian `[[wikilinks]]` between notes. A workflow change goes into this file or a skill, not only into a session note.

## Per task ([[ADR-001 Process]])

- Complex tasks (new node, new interface, new file format) get brainstorm, a short spec, a plan, then build. Simple tasks get a plan, then build. Design calls made without the owner are marked **[call]** and listed in the session note.
- Build with `superpowers:subagent-driven-development`: per plan task an `implementer`, then a `task-reviewer` (plus `content-reviewer` for guide text). One fix round for Critical/Important findings, then a scoped re-review. Still open after that: ask the owner. Minors go to the session note.
- Review results are posted as a PR comment.

## Merge rule ([[ADR-001 Process]])

- Claude merges its own PRs with a merge commit when: the review has no open Critical/Important finding, CI `build` is green for the PR's head commit, and no `#me` task blocks it. Stacked PRs merge base first.
- Wait on CI with `gh pr checks <n> --watch --interval 30` in the background, never with `sleep`.
- Never without the owner's OK: push to `main`, force-push, delete branches, change repo settings, discard working-copy changes you did not make. `.claude/hooks/guard.py` blocks the git and gh ones (a backstop, not a sandbox).

## Gates

- `source /opt/ros/lyrical/setup.bash && python3 scripts/verify.py` runs every gate and prints each exit code. CI runs the same script, except for a change in `docs/` only, where it runs the ledger check alone. It must pass on the branch head before a PR and before a merge. A docs-only commit on top needs the ledger check and a green CI `build`, not a second `verify`.
- Run it yourself and quote the exit codes; do not trust only a subagent's report.
- A new kind of check becomes a gate in `scripts/verify.py`, not a separate CI step. Every new check is shown failing once against a deliberate break, then restored.

## ROS 2 and Gazebo

- The workspace root is `~/ros2_ws`; run `colcon` there, never two builds at once.
- Use the CPU lidar ([[ADR-002 CPU lidar]]). The `gpu_lidar` sensor has crashed the Gazebo server on this machine's AMD driver, not every time and for an unknown reason. If a server ever has to render, use software rendering: `env -u MESA_LOADER_DRIVER_OVERRIDE GALLIUM_DRIVER=llvmpipe LIBGL_ALWAYS_SOFTWARE=1 gz sim -s ...`.
- Give every headless test run its own `GZ_PARTITION` and `ROS_DOMAIN_ID`, a time limit, and stop only processes it started.

## Git

- Branches `feat|fix|docs/t-NNN-slug`, one branch and PR per task off an up-to-date `main`; session notes use `docs/session-YYYY-MM-DD`. Conventional Commits, small commits, with the attribution trailer from the session's reminder.
- Stage specific files only, never `git add -A`. Write PR bodies and long messages to a file (`--body-file`, `git commit -F`).
- The guard hook needs `python3`. A hook error means the guard may be off: tell the owner.

## Code and content

- Implementers invoke `ponytail:ponytail` in `full` mode (never `ultra`): the smallest change that fully solves the task.
- Lint is `ament_flake8` (ROS 2 style: single quotes, 99 columns).
- The owner must be able to explain the code: plain names, short functions, a comment where the reason is not obvious.
- Contest facts and formulas need a public source in `docs/sources.md`, in own wording. The docs never describe something the code does not do.
