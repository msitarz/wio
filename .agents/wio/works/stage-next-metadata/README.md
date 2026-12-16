<!-- wio
id = "xk2n8n"
template = "feature.leaf"
roots = ["wio", "repo"]
depends_on = []
-->

# Stage session overrides and next_metadata

## Purpose

Replace the unused `Stage.continuable` flag with harness-aware `session` and
free-form `next_metadata` overrides resolved in `wio next` and `wio context` so
different agent harnesses can dispatch the same workflow stages with
harness-appropriate sessions, models, effort levels, and instructions without
hardcoding stage names.

## Goals

- Projects can declare stage-level `next_metadata` and per-harness
  `[stages.<name>.harnesses.<harness>]` overrides for both `session` and
  `next_metadata` in `.agents/wio/config.toml`, with `continuable` removed from
  the schema.
- `wio config check` rejects unknown harness names and invalid human-gate
  `session` overrides inside `[stages.<name>.harnesses.<harness>]` while
  allowing empty strings to clear a stage default.
- `wio next` and `wio next --json` resolve `session` and `next_metadata` for the
  active harness using the same `log.harnesses`, `prefer_harness`, and
  `WIO_PREFER_HARNESS` rules as `wio context` and `wio log`, falling back to
  stage top-level defaults when no single harness resolves.
- `wio context` resolves `session` for the active harness, omits removed
  `continuable` wording, and excludes `next_metadata` from worker bundles.
- `wio describe` and `docs/concepts.md` document the updated `Stage` schema,
  harness overrides, and `wio next` resolution rules accurately.

## Non-Goals

- Updating `.agents/wio/config.toml` stage definitions or
  `.agents/skills/wio-deliver/SKILL.md` to supply and consume `next_metadata` is
  left out of this Work.
- Adding a `--harness <name>` CLI flag to `wio` commands is deferred.
- Adding structured orchestrator fields (`tier`, `effort`, `read_only`) or a
  worker-facing `context_metadata` field is deferred.

## Assumptions

- **A-1**: Orchestrators and drivers reading `wio next` or `wio next --json`
  interpret the free-form `next_metadata` text according to their own harness
  capabilities.
- **A-2**: Callers needing to preview another harness's resolution without a
  `--harness` flag set the target harness session environment variable or
  `WIO_PREFER_HARNESS` when invoking `wio`.

## Mechanisms

- **Required configuration models
  ([src/wio/models/config.py](../../../../src/wio/models/config.py))**: Removes
  `Stage.continuable`, introduces `StageHarness`, and adds `next_metadata` and
  `harnesses` fields to `Stage`.
- **Required configuration validation
  ([src/wio/config/shape.py](../../../../src/wio/config/shape.py) and
  [src/wio/config/log_settings.py](../../../../src/wio/config/log_settings.py))**:
  Validates `StageHarness` human-gate `session` rules and checks
  `stages.<name>.harnesses` keys against `log.harnesses`.
- **Provisional shared stage resolution
  ([src/wio/formats/delivery.py](../../../../src/wio/formats/delivery.py) and
  [src/wio/formats/delivery.pyi](../../../../src/wio/formats/delivery.pyi))**:
  Adds `ResolvedStage` and `resolve_stage_settings` reusing `log.harnesses`,
  `prefer_harness`, and `WIO_PREFER_HARNESS` selection semantics.
- **Required `wio next` evaluation and rendering
  ([src/wio/next/state.py](../../../../src/wio/next/state.py),
  [src/wio/next/command.py](../../../../src/wio/next/command.py), and
  [src/wio/next/render.py](../../../../src/wio/next/render.py))**: Resolves
  `session` and `next_metadata` onto `NextStep` from `config` and the
  environment port and renders them in text and JSON output.
- **Required `wio context` header resolution
  ([src/wio/context/composition.py](../../../../src/wio/context/composition.py)
  and [src/wio/context/heading.py](../../../../src/wio/context/heading.py))**:
  Resolves the active harness's effective `session` before calling
  `heading.header` and drops `continuable` wording.
- **Required documentation and self-description updates
  ([src/wio/describe/schema_references.py](../../../../src/wio/describe/schema_references.py),
  [src/wio/describe/registry.py](../../../../src/wio/describe/registry.py), and
  [docs/concepts.md](../../../../docs/concepts.md))**: Replaces stale
  `continuable` documentation with `next_metadata` and per-harness stage
  override references.

## Constraints

- **Component isolation**: `wio.next` and `wio.context` share harness-resolution
  helpers only through `wio.formats` and never import each other or `wio.log`,
  verified by `tach check` (`make check`).
- **Pure read-only resolution**: Resolving stage `session` and `next_metadata`
  reads environment variables only through the injected `getenv` /
  `Environment` boundary, writes no log events, and never raises on unknown
  environment values, verified by unit tests in `tests/unit/formats/`,
  `tests/unit/next/`, and `tests/unit/context/`.
- **JSON compatibility and minimal surface**: `wio next --json` keeps every
  existing `NextStep` key, omits `"next_metadata"` when resolved to `None`, and
  emits no `"harness"` key, verified by `wio.next` unit and acceptance tests.
- **Superseded `continuable` test baseline**: Existing unit assertions for
  removed `Stage.continuable` behavior in
  [the describe authoring gap tests](../../../../tests/unit/describe/test_authoring_gaps.py),
  [the context heading tests](../../../../tests/unit/context/test_heading.py),
  [the config shape tests](../../../../tests/unit/config/test_shape.py), and
  [the config loader tests](../../../../tests/unit/config/test_loader.py) are
  updated or replaced for the new `Stage` schema without relaxing unrelated
  assertions, verified by `pytest -q` (`make check`).

## Visuals

Checked against baseline `043dbb8b`.

```mermaid
flowchart LR
    subgraph Before["Before (043dbb8b)"]
        B_cfg["config.toml [stages.&lt;name&gt;]: session, continuable"]
        B_ctx["wio context: prints session + continuable advice"]
        B_next["wio next [--json]: session from Stage only; no metadata"]
        B_cfg --> B_ctx
        B_cfg --> B_next
    end

    subgraph After["After (proposed)"]
        A_cfg["[CHANGED] Stage: drop continuable, add next_metadata + [NEW] harnesses.&lt;h&gt; (session, next_metadata)"]
        A_chk["[CHANGED] wio config check: validate StageHarness keys &amp; human gate"]
        A_res["[NEW] wio.formats: resolve_stage_settings(stage, log, getenv)"]
        A_next["[CHANGED] wio next [--json]: resolved session + next_metadata"]
        A_ctx["[CHANGED] wio context: resolved session only (no continuable, no next_metadata)"]
        A_cfg --> A_chk
        A_cfg --> A_res
        A_res --> A_next
        A_res --> A_ctx
    end
```

## Acceptance criteria

### **AC-1** `Stage` drops `continuable` and adds `next_metadata` and overrides

Projects can configure `next_metadata` and per-harness
`[stages.<name>.harnesses.<harness>]` overrides for `session` and
`next_metadata` in `.agents/wio/config.toml`, while removed `continuable` keys
are rejected as unknown keys.

Affected schema types in
[src/wio/models/config.py](../../../../src/wio/models/config.py):

```python
@dataclass(frozen=True)
class StageHarness:
    session: Literal["any", "fresh"] | None = None
    next_metadata: str | None = None

@dataclass(frozen=True)
class Stage:
    ...
    session: Literal["any", "fresh"] = "any"
    next_metadata: str | None = None
    harnesses: frozendict[str, StageHarness] = field(default=frozendict(), ...)
```

#### Loading valid stage overrides

- **Given** a `.agents/wio/config.toml` where `[stages.docs-review]` sets
  `session = "fresh"`, `next_metadata = "model=flash; read-only"`, and
  `[stages.docs-review.harnesses.codex]` sets `session = "any"` and
  `next_metadata = "model=luna; effort=low"`.
- **When** `wio config` loads and lists the configuration (`wio config list` or
  `wio config show`).
- **Then** `config.stages["docs-review"].next_metadata` equals
  `"model=flash; read-only"`, `config.stages["docs-review"].harnesses["codex"]`
  holds `StageHarness(session="any", next_metadata="model=luna; effort=low")`,
  and `Stage` has no `continuable` attribute.

#### Rejecting removed `continuable` key

- **Given** a `.agents/wio/config.toml` that sets `continuable = false` under
  `[stages.define]`.
- **When** `wio config check` runs.
- **Then** it exits non-zero and reports an unknown-key error at
  `stages.define.continuable`.

### **AC-2** `wio config check` validates stage harness overrides and human gates

`wio config check` rejects unknown harness names and invalid human-gate
overrides inside `[stages.<name>.harnesses.<harness>]` while permitting empty
strings in `next_metadata` to clear stage-level defaults.

#### Unknown harness override key

- **Given** a `.agents/wio/config.toml` containing
  `[stages.define.harnesses.unknown-agent]` where `unknown-agent` is not in
  `log.harnesses`.
- **When** `wio config check` runs.
- **Then** it exits non-zero with an error at `stages.define.harnesses` (or
  `stages.define.harnesses.unknown-agent`) naming `"unknown-agent"`.

#### Human gate with harness `session = "fresh"` override

- **Given** a stage with `gate = true`, `judge = "human"`, and
  `[stages.confirm.harnesses.codex]` setting `session = "fresh"`.
- **When** `wio config check` runs.
- **Then** it exits non-zero with an error at
  `stages.confirm.harnesses.codex.session` matching the human-gate refusal on
  `stages.confirm.session`.

#### Empty string in `next_metadata`

- **Given** a stage or `[stages.<name>.harnesses.<harness>]` entry setting
  `next_metadata = ""`.
- **When** `wio config check` runs.
- **Then** `wio config check` reports no error for `next_metadata`.

### **AC-3** Shared resolution resolves `session` and clears with empty strings

A shared resolution helper in `wio.formats` resolves effective stage `session`
and `next_metadata` from `Stage`, `Log`, and environment lookup, matching
`wio.log.identify` harness precedence and treating `""` as clearing any default.

Provisional helper boundary in
[src/wio/formats/delivery.pyi](../../../../src/wio/formats/delivery.pyi):

```python
@dataclass(frozen=True)
class ResolvedStage:
    session: Literal["any", "fresh"]
    next_metadata: str | None


def resolve_stage_settings(
    stage: Stage,
    log: Log,
    getenv: Callable[[str], str | None],
) -> ResolvedStage: ...
```

#### Single matched harness overrides stage defaults

- **Given** a stage with `session = "any"` and `next_metadata = "default hint"`,
  a `codex` override with `session = "fresh"` and `next_metadata = "luna"`, and
  `CODEX_THREAD_ID` present in `getenv`.
- **When** `resolve_stage_settings(stage, log, getenv)` runs.
- **Then** it returns `ResolvedStage(session="fresh", next_metadata="luna")`.

#### Partial harness override inherits missing fields and clears with empty string

- **Given** a stage with `session = "fresh"` and
  `next_metadata = "default hint"`, and a `claude-code` override setting only
  `next_metadata = ""` (with `session` omitted).
- **When** `resolve_stage_settings(stage, log, getenv)` runs with
  `CLAUDE_CODE_SESSION_ID` present.
- **Then** it returns `ResolvedStage(session="fresh", next_metadata=None)`.

#### Unmatched or ambiguous multi-harness environment falls back to top-level defaults

- **Given** a stage with `session = "any"`, `next_metadata = "default hint"`,
  and harness overrides for `claude-code` and `codex`.
- **When** neither harness variable is set, or both `CLAUDE_CODE_SESSION_ID`
  and `CODEX_THREAD_ID` are set with no matching entry in `WIO_PREFER_HARNESS`
  or `log.prefer_harness` (including `WIO_PREFER_HARNESS="none"`).
- **Then** `resolve_stage_settings(stage, log, getenv)` returns
  `ResolvedStage(session="any", next_metadata="default hint")`.

#### Nested harnesses disambiguated by `WIO_PREFER_HARNESS` or `log.prefer_harness`

- **Given** both `CLAUDE_CODE_SESSION_ID` and `ANTIGRAVITY_CONVERSATION_ID`
  are set, and `WIO_PREFER_HARNESS="antigravity"` (taking precedence over
  `log.prefer_harness`).
- **When** `resolve_stage_settings(stage, log, getenv)` runs.
- **Then** it applies the `antigravity` override if configured, falling back to
  stage top-level defaults for any unset field on `antigravity`.

### **AC-4** `wio next` outputs resolved `session` and `next_metadata` only

`wio next` and `wio next --json` attach the harness-resolved `session` and
`next_metadata` to `NextStep` without adding a `harness` field.

Affected interfaces in
[src/wio/next/state.py](../../../../src/wio/next/state.py):

```python
@dataclass(frozen=True)
class NextStep:
    ...
    prolog: str | None = None
    epilogs: tuple[ActionEpilog, ...] = ()
    completion_blockers: tuple[CompletionBlocker, ...] = ()
    next_metadata: str | None = None


def evaluate_next(
    works: Sequence[WorkSummary],
    records: Sequence[EffectiveRecord],
    config: Config,
    *,
    auto: bool = False,
    snapshots: RevisionSnapshots | None = None,
    getenv: Callable[[str], str | None] | None = None,
) -> tuple[NextStep, ...]: ...
```

#### `wio next --json` emits resolved `session` and conditional `next_metadata`

- **Given** an active ready Work whose proposed stage resolves to
  `session = "fresh"` and `next_metadata = "model=flash; read-only"` in the
  current harness environment.
- **When** `wio next --json` runs (`NextCommand.run` passes
  `self.environment.get` when `self.environment` is provided).
- **Then** the emitted JSON step has `"session": "fresh"`,
  `"next_metadata": "model=flash; read-only"`, and no `"harness"` key; when
  resolved `next_metadata` is `None` (or cleared by `""`) or status is
  `"done"`, `"next_metadata"` is omitted from the JSON object.

#### `wio next` text output displays resolved `session` and `next metadata`

- **Given** an active ready Work whose proposed stage resolves to
  `session = "fresh"` and `next_metadata = "model=flash; read-only"`.
- **When** `wio next` runs in text mode.
- **Then** the stage line includes `session: fresh` in its tags and the
  fresh-session `follow-up` wording, and an indented
  `next metadata: model=flash; read-only` line appears on the ready step
  (omitted when `next_metadata` is `None`).

### **AC-5** `wio context` resolves `session`, drops `continuable`, omits metadata

`wio context` header prints the harness-resolved `session` (`"any"` or
`"fresh"`) without `, do not continue it` wording and never emits
`next_metadata` in the bundle.

#### Per-harness `session` override in `wio context` header

- **Given** a stage with `session = "any"`, `[stages.<name>.harnesses.codex]`
  setting `session = "fresh"`, and `next_metadata = "model=luna"`.
- **When** `wio context` composes a bundle with `CODEX_THREAD_ID` set.
- **Then** the bundle header line reads `session: fresh` (never `continuable`
  or `do not continue it`) and neither the header nor the body contains
  `"model=luna"` or `next_metadata`.

#### Default `session` when no harness matches

- **Given** the same stage with no harness session variables set (or
  `Composition.environment` unset).
- **When** `wio context` composes a bundle.
- **Then** the bundle header line reads `session: any`.

### **AC-6** `wio describe` and `docs/concepts.md` match the new `Stage` contract

`wio describe` (text and `--json`) and `docs/concepts.md` accurately document
`Stage.session`, `Stage.next_metadata`, `[stages.<name>.harnesses.<name>]`,
empty-string clearing, and `wio next` harness resolution with all stale
`continuable` guidance removed.

#### Self-description parity in `wio describe`

- **Given** the updated
  [src/wio/describe/schema_references.py](../../../../src/wio/describe/schema_references.py)
  and [src/wio/describe/registry.py](../../../../src/wio/describe/registry.py).
- **When** `wio describe config --json` and `wio describe next --json` run (and
  text mode runs).
- **Then** no reference entry mentions `continuable` or `do not continue it`,
  and `wio describe` covers `next_metadata`, `[stages.<name>.harnesses.<name>]`
  validation against `log.harnesses`, `""` clearing, and `wio next`
  active-harness resolution.

#### Concepts documentation parity

- **Given** [docs/concepts.md](../../../../docs/concepts.md).
- **When** inspected for stage fields and session behavior.
- **Then** the `Stage` section documents `next_metadata` and per-harness
  `session` / `next_metadata` overrides and removes obsolete `continuable`
  descriptions.
