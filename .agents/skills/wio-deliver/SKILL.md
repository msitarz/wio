---
name: wio-deliver
description: >-
  Orchestrate delivering a wio Work stage-by-stage via `wio next --json` and
  fresh subagents. Use whenever the user asks to "deliver <work>", "deliver
  next work", or deliver a Work in this repository.
---

# Orchestrating `wio` delivery

Run the root session as a thin coordinator so each stage runs in a fresh,
low-context subagent while the root holds only the dispatch state.

## 1. Pick the Work and prepare the worktree

1. Run `uv run --no-sync wio next [<work>] --json`. If no Work id was given and
   multiple Works are ready, confirm which one to deliver unless the user asked
   for the next ready one.
2. Reuse or create `.claude/worktrees/<work>` for the Work branch, and run
   `UV_OFFLINE=1 make install` once if `.venv` does not exist in that worktree.

## 2. Stage dispatch loop

Repeat until delivery reaches a human gate or finishes:

1. Run `cd .claude/worktrees/<work> && uv run --no-sync wio next <work> --json`.
2. Stop and ask the user if:
   - `judge == "human"` (such as `confirm`),
   - a worker reports a false assumption (`contract-upkeep.UPK001`) or
     blocker, or
   - an agent gate fails twice on the same stage.
3. Otherwise launch **one** fresh subagent using the harness's subagent tool
   and any dispatch options in `next_metadata` (when present), and wait for it
   to finish without polling:
   - **Author stage (`gate == false`)**: pass the prior stage's commit SHA and
     touched-file manifest, and instruct it to run
     `wio context <work> <action> <stage>` (reading the printed file path if
     delivered to a file), complete only that stage in the worktree, iterate
     with targeted single tools (or `make changed`), let `git commit` (`prek`)
     run the full fast suite once, and commit using `wio trailers <work>
     <action> <stage> --items ID1,ID2` (comma-separated, no spaces). Remind it
     to inspect one sibling test before writing new CLI/JSON assertions,
     locate paths with search tools instead of guessing, re-read files after
     auto-formatting hooks modify them, and skip any standalone final
     `git status` check.
   - **Agent gate (`gate == true`, `judge == "agent"`)**:
     - Pass the prior stage's commit SHA and touched-file manifest; instruct the
       reviewer to run `wio context <work> <action> <stage>` (reading the
       printed file path if delivered to a file), skip re-reading rule files
       already printed in `--- rules ---`, inspect `HEAD` read-only via
       `git show <sha> --stat` and file-scoped reads/diffs (never full
       `git diff main..HEAD`), verify without repeating `make check` when
       `HEAD` already passed `prek` (except `implementation-review`), pass `-q`
       to `pytest`, and return `pass`/`fail`, findings, and the item/qualified
       rule IDs from `--- rules ---` for `--cite`.
     - Once the reviewer replies, commit `--allow-empty` from the root using
       `wio trailers <work> <action> <stage> --result pass --judge agent
       --items ID1,ID2 --cite KEY=pass` output (skipping standalone
       `git status`).

## 3. Slow tests and completion

1. After the final agent review passes (such as `docs-review`, or
   `implementation-review` in `minimal`), run `UV_NO_SYNC=1 UV_OFFLINE=1
   make slow` in the worktree (waiting passively or overlapping with the
   `confirm` prompt).
2. Retire the contract in 3 steps after human approval:
   - Run `wio trailers <work> <action> confirm --result pass --judge human
     --items ...`
   - Remove the contract with `git rm -r .agents/wio/works/<work>` (or the
     contract file)
   - Commit with those trailers
3. Skip re-running `make check` before pushing when `implementation-review`
   already passed `make check` and only docs/contract retirement changed since,
   then push and open the PR per [AGENTS.md](../../../AGENTS.md).
