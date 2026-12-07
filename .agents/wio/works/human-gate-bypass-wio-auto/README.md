<!-- wio
id = "kj04wz"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Human gate bypass via WIO_AUTO

## Purpose

Autonomous or unattended agent runs currently stall at every `judge = "human"`
gate because `wio next` requires a `Wio-Judge: human` commit record to advance,
so the `WIO_AUTO` environment variable lets callers opt in to bypassing human
approval gates without forging `Wio-Judge: human` trailers in git history while
always recording set `WIO_*` variables in the event log for auditability.

## Goals

- Setting `WIO_AUTO` to an enabled value causes `wio next` to bypass
  unconfirmed `judge = "human"` gates and advance to the next stage (or `done`)
  while keeping all agent-judged gates and explicit `fail`/`unknown` records
  enforced.
- Unsetting `WIO_AUTO` restores full human-gate enforcement without leaving
  forged `Wio-Judge: human` records in git history.
- Running `wio context` on a `judge = "human"` stage while `WIO_AUTO` is active
  reports that the human gate is bypassed instead of asking for driver
  confirmation, and `wio describe` documents `WIO_AUTO` and `WIO_*` logging.
- `wio.log` always records every set `WIO_*` environment variable (including
  `WIO_AUTO`) in event envelopes regardless of `log.record_env_vars` so session
  control state cannot be dropped by project config overrides.

## Non-Goals

- Bypassing agent-judged gates (`gate = true` without `judge = "human"`).
- Synthesizing commits, relaxing `wio trailers check`, or permitting forged
  `Wio-Judge: human` records in `wio trailers` or `wio log review`.
- Adding a persistent config setting in `.agents/wio/config.toml` or a CLI flag
  mirroring `WIO_AUTO`.
- Recording arbitrary non-`WIO_*` environment variables outside `log.harnesses`
  and `log.record_env_vars`.

## Assumptions

- **A-1**: Bypassing a `judge = "human"` gate in `wio next` skips the gate
  without writing any git commit or trailer, so when `WIO_AUTO` is later unset
  the unconfirmed human gate remains visible in `wio next` rather than falsify
  the immutable audit trail.
- **A-2**: `WIO_AUTO` accepts case-insensitive values (after stripping ASCII
  whitespace): `1`, `true`, `yes`, `on` enable bypass; unset, empty, `0`,
  `false`, `no`, `off` disable bypass; any other value raises `WioError`
  (exit `2`) during `wio next` or during bundle composition in `wio context` so
  typos fail loudly even before reaching a human gate.
- **A-3**: An explicit non-`pass` record (`fail` or `unknown`) on a
  `judge = "human"` gate in git history is not bypassed by `WIO_AUTO`, so an
  explicit rejection still triggers the normal back-edge.
- **A-4**: `WIO_*` environment variables are reserved for `wio` control and
  configuration state and never carry secrets, so unconditionally recording
  every set `WIO_*` variable in `Envelope.ids` is safe.

## Mechanisms

- `wio.env` ([ports.pyi](../../../../src/wio/env/ports.pyi) and
  [adapters.py](../../../../src/wio/env/adapters.py), which declare and
  implement `Environment`): adds a prefix-scoped lookup method on `Environment`
  for `WIO_*` variables and a runtime pure helper validating `WIO_AUTO` and
  raising `WioError` on invalid values.
- `wio.next` ([state.py](../../../../src/wio/next/state.py) and
  [command.py](../../../../src/wio/next/command.py), which evaluate Work
  readiness and run `wio next`): accepts `auto: bool = False` in
  `evaluate_next` and adds `environment: Environment | None = None` to
  `NextCommand` to read `WIO_AUTO` through `wio.env`.
- `wio.context` ([composition.py](../../../../src/wio/context/composition.py)
  and [guidance.py](../../../../src/wio/context/guidance.py), which compose
  bundles and render stage guidance): passes `Environment` into `Composition`
  so `Composition.compose` validates `WIO_AUTO` via `wio.env` and passes
  `auto: bool = False` into `stage_guidance`.
- `wio.log` ([identify.py](../../../../src/wio/log/identify.py), which
  collects session variables for `Envelope.ids`): merges every set `WIO_*`
  variable from `Environment` into `SessionIdentity.ids` independent of
  `log.record_env_vars`.
- `wio.cli.table` ([table.py](../../../../src/wio/cli/table.py), which wires
  CLI commands): passes `ProcessEnvironment` into `NextCommand` in `_next()`
  and into `Composition` in `_context()`.
- `wio.describe.registry`
  ([registry.py](../../../../src/wio/describe/registry.py), which documents
  command invariants offline): updates `next`, `context`, and `log` invariants
  to document `WIO_AUTO` and automatic `WIO_*` event logging.

The `WIO_AUTO` value vocabulary, `evaluate_next(..., *, auto: bool = False)`
bypass semantics, preservation of agent gates and non-`pass` records,
unconditional recording of set `WIO_*` variables in `Envelope.ids`, and
port-only environment access are required; the exact helper and prefix-method
names in `wio.env` and exact guidance prose in `wio.context` are provisional.

## Constraints

- `wio.next`, `wio.context`, and `wio.log` must read `WIO_AUTO` and `WIO_*`
  variables exclusively through the `wio.env.ports.Environment` port (never
  `os.environ` directly) and add no new cross-component dependencies in
  [tach.toml](../../../../tach.toml) (which enforces package isolation);
  verified at the Work level by `tach check`, unit tests injecting fake
  `Environment` adapters in `tests/unit/env/`, `tests/unit/next/`,
  `tests/unit/context/`, and `tests/unit/log/`, and review inspection of
  `src/wio/next/`, `src/wio/context/`, and `src/wio/log/`.
- `wio next` must remain strictly read-only and deterministic for any fixed
  `(history, works, config, WIO_AUTO)` input, writing nothing to the working
  tree, git repository, or event log; verified at the Work level by unit tests
  in `tests/unit/next/` and acceptance tests in `tests/acceptance/`.

## Visuals

Checked against `1be7443`. Only the affected packages and dependency edges
across `wio.cli`, `wio.next`, `wio.context`, `wio.log`, `wio.env`, and
`wio.describe` are shown; proposed modifications are marked `(changed)` and
new or updated edges are labeled.

### Before (`1be7443`)

```mermaid
flowchart LR
    cli["wio.cli (table)"]
    next["wio.next (NextCommand, evaluate_next)"]
    ctx["wio.context (Services, Composition, stage_guidance)"]
    log["wio.log (identify)"]
    env["wio.env (ports, adapters)"]
    desc["wio.describe (registry)"]
    cli --> next
    cli --> ctx
    cli --> log
    cli --> desc
    cli --> env
    ctx -- "ports (Services, delivery)" --> env
    log -- "ports (identify, sink)" --> env
```

### After (proposed)

```mermaid
flowchart LR
    cli["wio.cli (table, changed)"]
    next["wio.next (NextCommand, evaluate_next, changed)"]
    ctx["wio.context (Services, Composition, stage_guidance, changed)"]
    log["wio.log (identify, changed)"]
    env["wio.env (ports, adapters, auto helper, changed)"]
    desc["wio.describe (registry, changed)"]
    cli --> next
    cli --> ctx
    cli --> log
    cli --> desc
    cli --> env
    next -- "ports & auto helper (new)" --> env
    ctx -- "ports & auto helper (changed)" --> env
    log -- "ports with prefix lookup (changed)" --> env
```

## Acceptance criteria

### **AC-1** `WIO_AUTO` parsing validates enabled, disabled, and invalid values

A pure helper in `wio.env` (signature `auto_mode(environment: Environment) ->
bool`, function name provisional) reads `environment.get("WIO_AUTO")` and
deterministically classifies enabled, disabled, and invalid values on every
`wio next` and `wio context` run.

#### Disabled values

- **Given** `WIO_AUTO` is unset (`None`), empty (`""`), whitespace-only, or
  case-insensitively `"0"`, `"false"`, `"no"`, or `"off"` (ignoring surrounding
  ASCII whitespace).
- **When** the helper evaluates `environment`.
- **Then** it returns `False`.

#### Enabled values

- **Given** `WIO_AUTO` is case-insensitively `"1"`, `"true"`, `"yes"`, or
  `"on"` (ignoring surrounding ASCII whitespace).
- **When** the helper evaluates `environment`.
- **Then** it returns `True`.

#### Invalid values

- **Given** `WIO_AUTO` is set to any other value (such as `"maybe"` or `"2"`).
- **When** `wio next` runs, or `wio context` composes any valid
  `(work, action, stage)` request (whether or not the stage has
  `judge = "human"`).
- **Then** the helper raises `WioError` naming `WIO_AUTO` and the accepted
  values, causing the CLI to exit `2` with empty stdout.

### **AC-2** `wio next` bypasses unconfirmed `judge = "human"` gates under `WIO_AUTO`

`evaluate_next(works: Sequence[WorkSummary], records: Sequence[EffectiveRecord],
config: Config, *, auto: bool = False) -> tuple[NextStep, ...]` and
`NextCommand(settings, history, works, environment: Environment | None = None)`
bypass unconfirmed `judge = "human"` gates when `auto=True` while preserving
all other readiness, dependency, staleness, and gate rules.

#### Unconfirmed human gate bypassed when enabled and resurfaced when unset

- **Given** a Work whose next pending stage is a `judge = "human"` gate with no
  record in git history (or with a `pass` record judged by `agent`).
- **When** `wio next` runs with `WIO_AUTO` disabled (`auto=False`, or
  `NextCommand.environment is None`).
- **Then** `wio next` proposes that `judge = "human"` gate as ready with
  `judge = "human"`.
- **When** `wio next` runs with `WIO_AUTO` enabled (`auto=True`).
- **Then** `wio next` treats that `judge = "human"` gate as satisfied without
  mutating git history or the event log, advancing to the following stage in
  the pipeline (or to the next action, or `status = "done"` if no further
  stages remain).
- **And** if the bypassed `judge = "human"` gate completes an action that
  another Work's `after` references via `@dependencies:<action>` or
  `@descendants:<action>`, that action counts as complete while `auto=True` so
  dependent or parent Works unblock accordingly.
- **When** `WIO_AUTO` is later unset on the same git history (with no
  `Wio-Judge: human` record committed for the bypassed gate).
- **Then** `wio next` again surfaces the unconfirmed `judge = "human"` gate.

#### Explicit non-pass record on a human gate still triggers back-edge

- **Given** a Work with a non-`pass` record (`fail` or `unknown`) as the latest
  record on a `judge = "human"` gate.
- **When** `wio next` runs with `WIO_AUTO` enabled (`auto=True`).
- **Then** the gate is not bypassed and `wio next` triggers the normal
  back-edge (proposing the preceding stage when one exists, or retrying the
  gate when it is the first stage).

#### Agent-judged gates remain enforced

- **Given** a Work whose next pending stage is an agent-judged gate
  (`gate = true`, `judge = None`).
- **When** `wio next` runs with `WIO_AUTO` enabled (`auto=True`).
- **Then** the agent-judged gate is not bypassed and `wio next` still proposes
  it for review.

### **AC-3** `wio context` reflects `WIO_AUTO` on human-gate guidance

`Composition` adds `environment: Environment | None = None` (wired with
`ProcessEnvironment` in `wio.cli.table._context()`, preserving existing
7-argument construction when omitted) and passes the validated `auto: bool`
flag into `stage_guidance(settings: Settings, stage_name: str, skill:
FoundSkill | None, *, auto: bool = False) -> str` so human-gate guidance
reflects active `WIO_AUTO` bypass.

#### Human gate with `WIO_AUTO` enabled

- **Given** a `judge = "human"` stage and `WIO_AUTO` enabled.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** the command exits `0`, its compiled stage guidance notes that
  `WIO_AUTO` is active and bypasses human confirmation (without instructing the
  session to record `--judge human`), and `CompiledBundle.size` and
  `CompiledBundle.id` reflect the composed bundle text.

#### Human gate with `WIO_AUTO` disabled

- **Given** a `judge = "human"` stage and `WIO_AUTO` disabled (or
  `Composition.environment is None`).
- **When** `wio context <work> <action> <stage>` runs.
- **Then** existing human-approval guidance is preserved unchanged.

#### Non-human stage with `WIO_AUTO` enabled

- **Given** a non-human stage (`goal` or `skill`) and `WIO_AUTO` enabled.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** its stage guidance is unchanged.

### **AC-4** `wio describe` documents `WIO_AUTO` and automatic `WIO_*` logging

`describe_command("next")`, `describe_command("context")`, and
`describe_command("log")` (in both text and `--json` output) document
`WIO_AUTO` and automatic `WIO_*` event logging offline.

#### `wio describe next`

- **Given** `wio describe next` (text and `--json`).
- **When** invoked offline.
- **Then** its invariants state that setting `WIO_AUTO` bypasses unconfirmed
  `judge = "human"` gates without bypassing agent-judged gates or explicit
  non-`pass` records.

#### `wio describe context`

- **Given** `wio describe context` (text and `--json`).
- **When** invoked offline.
- **Then** its invariants state that `WIO_AUTO` adjusts `judge = "human"` stage
  guidance to reflect active bypass.

#### `wio describe log`

- **Given** `wio describe log` (text and `--json`).
- **When** invoked offline.
- **Then** its invariants state that set `WIO_*` environment variables are
  always recorded in event envelopes regardless of `log.record_env_vars`.

### **AC-5** Event log always records set `WIO_*` variables regardless of config

`wio.env.ports.Environment` adds `with_prefix(self, prefix: str) ->
Mapping[str, str]` (method name provisional; implemented by
`ProcessEnvironment` and test fakes), and `wio.log.identify.identify(log: Log,
environment: Environment, stdio: Stdio) -> SessionIdentity` always merges every
set `WIO_*` variable into `SessionIdentity.ids` (and thus `Envelope.ids`)
regardless of `log.record_env_vars`.

#### Set `WIO_*` variables recorded even with empty `log.record_env_vars`

- **Given** `log.record_env_vars = ()` (empty) and `WIO_AUTO="1"`,
  `WIO_HOME="/tmp/wio"`, and `SECRET_TOKEN="hunter2"` in the environment.
- **When** `identify` runs (during `wio context`, `wio trailers --result`, or
  `wio log review`).
- **Then** `SessionIdentity.ids` (and the serialized event envelope) contains
  `WIO_AUTO="1"` and `WIO_HOME="/tmp/wio"` in deterministic sorted key order
  after any configured harness or `log.record_env_vars` entries, and does not
  contain `SECRET_TOKEN`.

#### Configured `WIO_*` variable is not duplicated

- **Given** a `WIO_*` variable (such as `WIO_PREFER_HARNESS`) is already listed
  in `log.harnesses` or `log.record_env_vars`.
- **When** `identify` runs.
- **Then** it appears once in its first-occurrence position without
  duplication.

#### No `WIO_*` variable set

- **Given** no `WIO_*` variable is set in the environment.
- **When** `identify` runs.
- **Then** no `WIO_*` key is added to `SessionIdentity.ids` and existing
  harness and `log.record_env_vars` ordering is preserved.

#### `WIO_LOG="off"` still short-circuits recording

- **Given** `WIO_LOG="off"`.
- **When** `LogSink.write` runs.
- **Then** recording still short-circuits before calling `identify` and writes
  no event.

## Additional context

- Existing human-gate separation rules live in
  [src/wio/config/README.md](../../../../src/wio/config/README.md) (which
  documents `judge = "human"` gate constraints) and
  [src/wio/next/README.md](../../../../src/wio/next/README.md) (which
  documents how `wio next` evaluates gates and `Wio-Judge`).
- Existing session identification and envelope recording rules live in
  [src/wio/log/README.md](../../../../src/wio/log/README.md) (which documents
  `Envelope.ids` and `log.record_env_vars`).
