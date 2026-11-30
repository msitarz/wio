<!-- wio
id = "dn5dxg"
template = "feature.leaf"
roots = ["wio", "repo"]
depends_on = []
-->

# Separate human approval gates from agent review gates

## Purpose

Remove the ambiguity of mixing automated fresh-session agent review with human
sign-off in a single stage by making `judge = "human"` gates pure human
approval checkpoints (with no `goal`, `skill`, or `session = "fresh"`) and
splitting wio's own review-plus-confirm stages accordingly.

## Goals

- Enforce in `wio.config` validation that a `judge = "human"` gate sets neither
  `goal`, `skill`, nor `session = "fresh"` (and does not require `goal` or
  `skill`).
- Handle pure human approval gates cleanly in `wio.context` (without failing on
  missing `goal`/`skill`) and in `wio.next` (advising the current session to
  confirm with the human driver and record `Wio-Judge: human`, with no fresh
  session).
- Split `review-contract`, `review-amendment`, and `docs-review` in
  `.agents/wio/config.toml` into fresh-session agent review gates followed by
  pure human approval gates (`confirm-contract`, `confirm-amendment`,
  `confirm-docs`).

## Non-Goals

- Changing how `judge = "agent"` gates or non-gate stages validate `goal` and
  `skill`.
- Adding interactive prompts or automated git commits to `wio next` or
  `wio context`.

## Assumptions

None.

## Mechanisms

- `wio.config` validation checks stage definitions for `judge = "human"`
  constraints (`goal`, `skill`, `session`).
- `wio.context` renders pure human approval gates cleanly when `goal` and
  `skill` are absent.
- `wio.next.render` renders clear human-approval follow-up guidance for pure
  human gates.
- `.agents/wio/config.toml` updates `define-feature`, `amend-contract`,
  `typed-boundary`, and `integrate` stage presets to pair each fresh-session
  agent review gate with a pure human confirmation gate.

## Constraints

- **C-1 Existing non-human stages unchanged.** Stages without `judge = "human"`
  keep their existing `goal` / `skill` exclusivity and requirement rules.
- **C-2 Backward-compatible audit records.** `wio trailers check` continues to
  require `Wio-Judge: human` on `judge = "human"` gates and accepts existing
  history records.

## Acceptance criteria

### **AC-1** `wio config check` enforces pure human approval gates

A stage with `gate = true` and `judge = "human"` passes `wio config check` with
neither `goal` nor `skill` and default `session = "any"`, and fails with an
error diagnostic if it sets `goal`, `skill`, or `session = "fresh"`.

### **AC-2** `wio context` and `wio next` support pure human approval gates

Running `wio context <work> <action> <stage>` on a pure `judge = "human"` gate
succeeds (exit 0) without requiring `goal` or `skill`, and `wio next` reports
the stage with `gate = true`, `session = "any"`, `judge = "human"` and
follow-up guidance to confirm with the human driver and run `wio next` once
committed.

### **AC-3** `.agents/wio/config.toml` separates agent review from human approval

In `.agents/wio/config.toml`, `review-contract`, `review-amendment`, and
`docs-review` are fresh-session agent review gates (`session = "fresh"`, no
`judge = "human"`), followed by pure human approval gates (`confirm-contract`,
`confirm-amendment`, `confirm-docs` with `gate = true`, `judge = "human"`, and
no `goal`, `skill`, or `session = "fresh"`), and `wio config check` passes.
