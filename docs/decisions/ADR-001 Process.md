---
status: accepted
date: 2026-12-26
---
# ADR-001 Process taken over from iso20022-edu

**Decision:** The owner's workflow from their iso20022-edu project is used here: an Obsidian vault in `docs/` with a ledger, ADRs and session notes; one branch and PR per task; complex tasks get a spec and a plan, simple ones a plan; an implementer and reviewers per task; one `verify` script for all gates. Claude merges its own PRs when the review has no open Critical or Important finding, CI is green for the head commit and no `#me` task blocks it. Claude writes all code; the owner decides, reviews and must be able to explain the result.

**Why:** It worked there, and the owner asked for the same flow.

**What differs:** scripts and the guard hook are in Python, because a ROS 2 machine always has it and Node is not installed. CI runs `verify` itself in the `ros:lyrical` container, so the two cannot drift apart; for a change in `docs/` only it runs the ledger check alone (T-022). The content reviewer checks the guide against the code and public sources.

**Alternatives:** the owner merges every PR (slower; already delegated there). See [[Project Plan]].
