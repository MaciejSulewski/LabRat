# T-022 Short CI for a change in docs/ only

> **For agentic workers:** use superpowers:subagent-driven-development. One task.

**Goal:** when nothing outside `docs/` changed, the CI `build` job runs only the ledger check.

**Spec:** none; a simple task. The model is PR 129 of MaciejSulewski/iso20022-edu.

## Global Constraints

- The `build` job always runs and reports (no `paths-ignore`).
- Any difference outside `docs/`, or any git error, runs everything.
- No new dependency, no new action.

## Review Focus

- A file moved from outside `docs/` into `docs/` runs everything.
- A pull request (base is `HEAD^1` of the merge commit) and a push to main (`github.event.before`).
- git in a container may refuse the workspace as not safe: then everything would run, always.

## Task 1: The workflow and the rules

**Files:** `.github/workflows/ci.yml`, `CLAUDE.md` ("Gates").

- [ ] In `ci.yml`: checkout with `fetch-depth: 0`; a step `changes` that marks
  `$GITHUB_WORKSPACE` as a git `safe.directory`, sets `docs_only=false`, and sets it to `true` only
  if `git diff --quiet "$BASE" HEAD -- . ':(exclude)docs'` succeeds, with
  `BASE: ${{ github.event_name == 'push' && github.event.before || 'HEAD^1' }}`; it writes
  `docs_only` to `$GITHUB_OUTPUT` and to the log. The rosdep step and `verify.py` run when it is
  not `true`; `python3 scripts/check_ledger.py` runs when it is.
- [ ] Run the step's script locally on real commits and on a scratch repository: docs only gives
  true; code only, code and docs, a move from outside into `docs/`, an unknown base give false.
- [ ] In `CLAUDE.md`, "Gates": say that CI runs `verify.py`, except for a change in `docs/` only,
  where it runs the ledger check.
- [ ] Commit.
