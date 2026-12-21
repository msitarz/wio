# wio's own workflow

This repository builds wio on wio. Its live configuration is in
[.agents/wio/config.toml](../.agents/wio/config.toml), its templates in
[.agents/wio/templates](../.agents/wio/templates), and its rulesets in
[.agents/wio/rules](../.agents/wio/rules). Engine concepts live in
[concepts.md](concepts.md). To explore this workflow, diagnose past session
telemetry, or evolve it safely, use
[`wio-guide`](../.agents/skills/wio-guide/SKILL.md) (read-only workflow Q&A),
[`wio-analyse`](../.agents/skills/wio-analyse/SKILL.md) (read-only session
analysis), and
[`wio-workflow-tune`](../.agents/skills/wio-workflow-tune/SKILL.md)
(progressive workflow tuning).

## 1. Overview

Four actions cover a Work's lifecycle: `define` (turn intent into a confirmed
contract), `deliver` (build and review it, then promote lasting docs), and two
on-demand actions, `amend` (change intent and invalidate delivery) and `ratify`
(align wording/diagrams with what was built without changing guarantees).

```mermaid
flowchart LR
    D[define] --> RC{review-contract}
    RC -->|pass, confirm required| DC{confirm}
    RC -->|pass, confirm bypassed| DEL[deliver]
    RC -->|fail| D
    DC -->|pass| DEL
    DC -->|fail| RC
    DEL --> PS[promote-describe] --> SR{describe-review}
    SR -->|fail| PS
    SR -->|pass| PD[promote-docs] --> DR{docs-review}
    DR -->|fail| PD
    DR -->|pass, confirm required| C{confirm}
    DR -->|pass, confirm bypassed| END[Retired]
    C -->|pass| END
    C -->|fail| DR
```

## 2. What a contract states

A contract states *what* must become true (purpose, goals, non-goals,
assumptions, acceptance criteria, constraints) and never stores a status field;
progress lives in git commit trailers (`Wio-*`). Templates define the required
sections and item-id patterns checked by `wio contracts check`.

## 3. Defining a Work

### From draft to leaf or parent

Every Work starts from `feature.draft` via
`wio contracts new feature --title <title>` (or directly from a leaf template
via `--template`). The `define` stage delegates its procedure to the
[`wio-define`](../.agents/skills/wio-define/SKILL.md) skill, which guides
current-state grounding, outcome splitting, template selection, progressive
intent discovery, and fresh `review-contract` handoff (and can be regenerated
with [`wio-define-meta`](../.agents/skills/wio-define-meta/SKILL.md) if the
project's workflow or maturity stage changes). It rewrites the contract into
`feature.leaf` (new module boundaries or `.pyi` stubs), `direct` (small,
declarative, or single-boundary changes that still promote docs and
`wio describe`), `minimal` (small internal changes or bug fixes that change
neither `wio describe` nor docs), or `feature.parent` (integrates children).

### When to split

Split into a parent and children when a Work has multiple independently
deliverable outcomes. A parent is defined before its children and delivered
after them; shared boundaries are extracted into a leaf that sibling leaves
depend on.

### The contract root

Contract-authoring stages (`define`, `amend`, `ratify` and their gates) select
the `contract` root so they receive the `contracts` and `writing` rulesets.

## 4. Delivering a Work

### Delivery pipelines

- `typed-boundary` (`feature.leaf`): `architecture` → `architecture-review` →
  `wiring` → `wiring-review` → `implementation` → `implementation-review`,
  catching boundary mistakes before implementation starts, followed by
  `promote-describe` → `describe-review` → `promote-docs` → `docs-review` →
  `confirm`.
- `direct` (`direct`): `implementation` → `implementation-review`, followed by
  `promote-describe` → `describe-review` → `promote-docs` → `docs-review` →
  `confirm`, for small, declarative, or single-boundary changes with no new
  module boundaries or `.pyi` stubs.
- `minimal` (`minimal`): `implementation` → `implementation-review` →
  `confirm`, for small internal changes or bug fixes that affect neither
  `wio describe` nor `README.md` / `GLOSSARY.md`.
- `integrate` (`feature.parent`): `integration` → `system-review`, followed by
  `promote-describe` → `describe-review` → `promote-docs` → `docs-review` →
  `confirm`.

In every pipeline, `confirm` is subject to automatic bypass under `WIO_AUTO`.

### Keeping CLI guidance current

`promote-describe` checks whether the Work changes what an agent needs to know
from [`wio describe`](../src/wio/describe/README.md) and updates the affected
guidance. Invocation changes travel with the implementation so the parser
parity checks pass at each commit. `describe-review` checks the affected
guidance against the verified behavior and reviews changed entries in text and
JSON before documentation promotion. Targeted fixes get the same guidance
check at `fix-review`.

### Retiring a contract

In pipelines that include `promote-docs`, that stage carries lasting rules,
reasons, and diagrams into the touched `README.md` and `GLOSSARY.md` files and
reconciles affected sections and open points in [concepts.md](concepts.md) (and
this file when the repository's workflow changes). Keep the selected contracts
available for `docs-review`; on failure, keep them and redo `promote-docs`.

With human confirmation required, record the final agent review pass
(`docs-review`, or `implementation-review` in `minimal`) and keep the contracts
until the commit that records a `confirm` pass. When `WIO_AUTO` bypasses
`confirm`, retire the contracts in the commit that records that final agent
review pass. Generate the completion commit trailers while the contracts still
exist, then delete the contracts in that commit. Run `wio next` before
committing to see the delivery PR handoff.

### Action guidance

`wio next` shows the `define` and `deliver` prologs before their ready stages'
context commands. Both prologs direct agents to a dedicated worktree under
`.claude/worktrees/`. After successful completion, open or update the contract
PR for `define` or the delivery PR for `deliver`.

`define` also sets `completion_ref = "refs/remotes/origin/main"`, so once
`define` finishes locally, `wio next` keeps `deliver` blocked (while still
showing the `define` PR epilog) until the definition lands on `origin/main` and
the delivery checkout includes that landed commit.

## 5. Changing a contract

- **`amend`** (on demand): changes criteria, assumptions, or constraints after
  driver approval and invalidates `deliver`.
- **`ratify`** (on demand): updates wording, diagrams, or links to match the
  implementation without changing any guarantee; does not invalidate `deliver`.

## 6. Gates

Every review stage is a gate (`gate = true`, `session = "fresh"`) so the
reviewer judges the artifact without the author's context. The separate
`confirm` gate requires driver confirmation before recording
`Wio-Result: pass` with `Wio-Judge: human`. `WIO_AUTO` bypasses an unconfirmed
human gate under the usual gate rules and leaves agent reviews in the pipeline.

## 7. Checking workflow files after every edit

A config, a template, a contract, a rule, or a lockfile with an error is
refused or misread by the commands that need it, so an agent that edits one
needs to be told at once. `wio check` prints the diagnostics across all
selected topics and exits `1` on an error, and each project decides how its
harness runs it. This repository checks workflow files after every edit and
before every commit that changes them:

- **When an agent edits workflow files.**
  [`.claude/settings.json`](../.claude/settings.json) configures a `PostToolUse`
  hook after `Edit`, `Write`, `MultiEdit`, and `Bash` that runs
  [`scripts/post-edit-hook.sh`](../scripts/post-edit-hook.sh) and
  [`scripts/post_edit_hook.py`](../scripts/post_edit_hook.py) (shared across
  Claude Code, Codex, and Antigravity; see
  [`.claude/settings.json`](../.claude/settings.json) for the live hook entry):

  ```json
  {
    "hooks": {
      "PostToolUse": [
        {
          "matcher": "Edit|Write|MultiEdit|Bash",
          "hooks": [
            {
              "type": "command",
              "command": "./scripts/post-edit-hook.sh claude"
            }
          ]
        }
      ]
    }
  }
  ```

  When edited files match `.agents/wio/config.toml` (`config`),
  `.agents/wio/rules/` (`rules`), `.agents/wio/templates/` (`templates`), or
  `.agents/wio/works/` (`contracts`), the hook groups the matched topics per
  resolved worktree root in canonical order (`config`, `rules`, `templates`,
  `contracts`) and runs one `wio check <topics...>` invocation per root
  (preferring `<root>/.venv/bin/wio` and falling back to `uv run wio`), so
  multi-topic edits load the config once. The check reads the whole tree and is
  given no file names, because a duplicate id, a cycle, and a dependency span
  files, so an edit of one contract or rule can break another. The hook reports
  an error only (`returncode == 1` exits `2` with diagnostics on standard error
  for Claude Code and Codex): a warning or a note is one `wio check` away. A
  check that exits with anything other than `1`, such as `2` when
  `.agents/wio/config.toml` is missing or unreadable, is silent and does not
  block the edit. A project that has `wio` on its `PATH` can run `wio check`
  when `wio` is on `PATH` instead of `uv run wio check`, and another harness
  does the same with its own hook.
- **When a commit changes workflow files.** The `wio-check` hook of
  [`prek.toml`](../prek.toml) runs `uv run wio check` (with `UV_NO_SYNC = "1"`,
  `UV_OFFLINE = "1"`, and `pass_filenames = false`) whenever any staged file
  matches `.agents/wio/` (`config.toml`, `wio.lock`, `rules/`, `templates/`, or
  `works/`) or `.agents/skills/`. It is passed no file names, and does not run
  for a commit that changes none of those paths. A commit that only deletes a
  Work does not run the hook, because `prek` passes only files that exist, and
  abandoning or retiring a Work also edits dependents or tracked files when
  needed.
