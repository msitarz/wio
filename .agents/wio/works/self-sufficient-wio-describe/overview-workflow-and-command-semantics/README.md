<!-- wio
id = "y89xkf"
template = "feature.leaf"
roots = ["wio"]
depends_on = ["qpwkxp", "kj04wz"]
-->

# Engine overview workflow model and command semantics

## Purpose

`wio describe` currently presents isolated commands and misleading concept
definitions without explaining project initialization, the end-to-end runtime
loop, state boundaries, or gate and review rules, leaving agents unable to
figure out how `wio` commands fit together without external documentation.

## Goals

- The engine overview defines `Action` and `Stage` accurately without false
  claims about built-in actions or mandatory fresh sessions on every gate.
- `wio describe` exposes a structured workflow overview in both text and JSON
  covering project bootstrap (`wio init`), the stage loop, state boundaries,
  `WIO_AUTO` human-gate bypass, and the distinction between `wio log review`
  and `wio trailers --result`.
- Per-command invariants on `init`, `next`, `context`, `log`, `trailers`, and
  `lock` state the real initialization, stage-progression, back-edge,
  human-gate / `WIO_AUTO`, unconditional `WIO_*` logging, lock-warning, and
  review-logging semantics.

## Non-Goals

- Fixing CLI flag synopses or parser-backed anti-drift tests (owned by
  [fzzxm7](../cli-form-parity-and-anti-drift/README.md)).
- Adding file-format or config-schema `ReferenceTable`s (owned by
  [16qthq](../schema-and-file-format-references/README.md)).
- Changing runtime behavior of `wio init`, `wio next`, `wio context`,
  `wio log`, `wio trailers`, or `wio lock`.

## Assumptions

- **A-1**: Adding a `workflow` tuple field (with a default empty tuple) to
  `EngineDescription` in
  [models.py](../../../../../src/wio/describe/models.py) is an acceptable
  additive change to `wio describe --json` that preserves all existing keys.

## Mechanisms

- `src/wio/describe/models.py`
  ([models.py](../../../../../src/wio/describe/models.py), which defines
  immutable descriptor dataclasses): adds the frozen `workflow` field (and step
  model) to `EngineDescription`.
- `src/wio/describe/registry.py`
  ([registry.py](../../../../../src/wio/describe/registry.py), which builds
  `EngineDescription` and `CommandDescription`): corrects `_CONCEPTS`, defines
  the workflow overview entries, and aligns `invariants` on `init`, `next`,
  `context`, `log`, `trailers`, and `lock`.
- `src/wio/describe/render.py`
  ([render.py](../../../../../src/wio/describe/render.py), which renders text
  and JSON descriptions): renders the `Workflow:` section in
  `render_engine_text` and serializes `workflow` in `render_engine_json`.

The corrected concept definitions, workflow content, per-command behavioral
invariants, and additive `"workflow"` key in `wio describe --json` are
required; the exact dataclass name and field names of individual workflow items
are provisional.

## Constraints

- `EngineDescription` and any new workflow dataclass must remain frozen with
  tuple-backed immutable fields so `dataclasses.asdict` produces deterministic
  single-line JSON; verified at the Work level by unit tests in
  `tests/unit/describe/`.

## Acceptance criteria

### **AC-1** Engine overview concepts accurately describe actions and stages

`describe_engine(commands: Sequence[str] | None = None) -> EngineDescription`
(and `wio describe` in text and `--json` modes) corrects the misleading
`Action` and `Stage` concept entries while preserving all existing overview
keys (`version`, `summary`, `exit_codes`, `concepts`, `commands`).

- `Action` states that actions are project-configured in `[actions]` with none
  built in (naming `define` or `deliver` only as examples, not built-ins).
- `Stage` states that gates (`gate = true`) record a result, may require a
  fresh session (`session = "fresh"`), and when `judge = "human"` disallow
  `goal`, `skill`, and `session = "fresh"` (and may be bypassed while
  unconfirmed via `WIO_AUTO`).
- No concept entry contradicts `wio.config.shape` or `wio.next.state`.

### **AC-2** Engine overview exposes bootstrap, runtime loop, and state boundaries

`EngineDescription` adds a frozen tuple field
`workflow: tuple[WorkflowStep, ...] = ()` (where the element dataclass name and
fields are provisional) that `render_engine_text(engine: EngineDescription) ->
str` prints under a `Workflow:` section and
`render_engine_json(engine: EngineDescription) -> str` serializes under
`"workflow"`.

- The workflow section covers four distinct operational facts:
  1. **Bootstrap**: `wio init` writes a minimal valid `.agents/wio/config.toml`
     with `[works.defaults.actions]` so template-less Works can be created via
     `wio contracts new` immediately; templates, rulesets, roots, and
     `.agents/wio/wio.lock` (`wio lock`) can be added incrementally.
  2. **Runtime loop**: `wio next` → `wio context <work> <action> <stage>` →
     perform work → `wio trailers <work> <action> <stage> ...` → `git commit`
     with those trailers → `wio next`; plus `wio trailers none` for commits
     outside a Work and `wio trailers fold` for squash-merge pull requests.
  3. **State boundaries**: Work contracts are static specs in git; progress
     lives in `Wio-*` git commit trailers (read by `wio next`); the event log
     is per-clone JSONL stored outside the repo under `$WIO_HOME/log/` (where
     `$WIO_HOME` defaults to `~/.agents/wio`, so `~/.agents/wio/log/` by
     default) and always records set `WIO_*` environment variables.
  4. **Gates and reviews**: `wio trailers <work> <action> <stage> --result <r>`
     both prints trailers for a commit and records a review event in the clone
     log (advancing `wio next` once committed), whereas `wio log review` only
     records a clone log event without producing trailers or advancing
     `wio next`; setting `WIO_AUTO` bypasses unconfirmed `judge = "human"`
     gates in `wio next` without forging `Wio-Judge: human` commits (while
     agent-judged gates and explicit non-`pass` records stay enforced).
- `render_engine_text` and `render_engine_json` remain deterministic and end in
  a single newline.

### **AC-3** Command invariants capture real behavioral rules for workflow commands

`describe_command(name: str) -> CommandDescription` exposes accurate behavioral
invariants for `init`, `next`, `context`, `log`, `trailers`, and `lock`
matching the live component logic (preserving and aligning with the invariants
introduced by `qpwkxp` and `kj04wz`).

- **`init`**
  ([qpwkxp](../../minimal-project-initialization-wio-init/README.md), which
  specifies `wio init`): invariants state that `wio init` writes a minimal
  valid `.agents/wio/config.toml` with `[works.defaults.actions]` and refuses
  without overwriting when `.agents/wio/config.toml` already exists or outside
  a git repository.
- **`next`** ([next/state.py](../../../../../src/wio/next/state.py), which
  evaluates Work readiness, and
  [kj04wz](../../human-gate-bypass-wio-auto/README.md), which specifies
  `WIO_AUTO` bypass): invariants state that `wio next` reads progress only from
  git commit `Wio-*` trailers (never the working tree or event log), that a
  gate result other than `pass` proposes redoing the preceding stage when a
  prior stage exists (back-edge) or retrying the gate itself when it is the
  first stage, that a `judge = "human"` gate requires `Wio-Judge: human` with
  `Wio-Result: pass` to advance unless bypassed while unconfirmed via
  `WIO_AUTO` (without bypassing agent-judged gates or explicit non-`pass`
  records), and that `on_demand` actions are skipped unless already started in
  git history.
- **`context`** ([context/command.py](../../../../../src/wio/context/command.py)
  and [context/guidance.py](../../../../../src/wio/context/guidance.py), which
  deliver bundles and stage guidance): invariants state that `wio context`
  checks `.agents/wio/wio.lock` non-blockingly and reports drift warnings on
  stderr while still exiting `0`, delivers stage `goal` text, `SKILL.md`
  guidance for `skill` stages, or human-approval guidance for `judge = "human"`
  stages, and adjusts `judge = "human"` guidance when `WIO_AUTO` is active.
- **`log`** ([log/locate.py](../../../../../src/wio/log/locate.py) and
  [log/review.py](../../../../../src/wio/log/review.py), which locate logs and
  record reviews): invariants state that logs live per clone under
  `$WIO_HOME/log/` (where `$WIO_HOME` defaults to `~/.agents/wio`, so
  `~/.agents/wio/log/` by default), always record set `WIO_*` environment
  variables in event envelopes regardless of `log.record_env_vars`, and that
  `log review` auto-resolves the reviewed commit from git history without
  printing commit trailers or advancing `wio next`.
- **`trailers`** ([trailers/write.py](../../../../../src/wio/trailers/write.py),
  [trailers/check.py](../../../../../src/wio/trailers/check.py), and
  [trailers/later.py](../../../../../src/wio/trailers/later.py), which write
  and check records): invariants state that `--result` is required on gates and
  forbidden on non-gates, that `--judge` accepts `human` or `agent` (defaulting
  to `agent` with `--result` and refused without `--result`), that passing
  `--result` or `--cite` also writes a review event to the clone log, and that
  `check --require` exempts git-generated subjects (`Merge `, `Revert `,
  `Reapply `, `fixup! `, `squash! `) while `check` without `--require` checks
  pull request bodies or ranges leniently.
- **`lock`** ([lock/command.py](../../../../../src/wio/lock/command.py), which
  writes and checks `.agents/wio/wio.lock`): invariants state that
  `wio lock check` exits `1` on drift, missing, or malformed lockfile and `2` on
  invalid config, and that `wio context` performs a non-blocking lockfile
  check.

## Additional context

- Parent contract [7hhak8](../README.md) defines the inherited offline,
  determinism, and `tach.toml` constraints.
- Prerequisite Works
  [qpwkxp](../../minimal-project-initialization-wio-init/README.md) and
  [kj04wz](../../human-gate-bypass-wio-auto/README.md) establish `wio init`
  and `WIO_AUTO` / `WIO_*` logging before `y89xkf` is delivered.
