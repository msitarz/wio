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
approval gates without forging `Wio-Judge: human` trailers in git history.

## Goals

- Setting `WIO_AUTO` to an enabled value causes `wio next` to bypass
  unconfirmed `judge = "human"` gates and advance to the next stage (or `done`)
  while keeping all agent-judged gates and explicit `fail`/`unknown` records
  enforced.
- Unsetting `WIO_AUTO` restores full human-gate enforcement without leaving
  forged `Wio-Judge: human` records in git history.
- Running `wio context` on a `judge = "human"` stage while `WIO_AUTO` is active
  reports that the human gate is bypassed instead of asking for driver
  confirmation, and `wio describe` documents `WIO_AUTO`.

## Non-Goals

- Bypassing agent-judged gates (`gate = true` without `judge = "human"`).
- Synthesizing commits, relaxing `wio trailers check`, or permitting forged
  `Wio-Judge: human` records in `wio trailers` or `wio log review`.
- Adding a persistent config setting in `.agents/wio/config.toml` or a CLI flag
  mirroring `WIO_AUTO`.

## Assumptions

- **A-1**: Bypassing a `judge = "human"` gate in `wio next` skips the gate
  without writing any git commit or trailer, so when `WIO_AUTO` is later unset
  the unconfirmed human gate remains visible in `wio next` rather than falsify
  the immutable audit trail.
- **A-2**: `WIO_AUTO` accepts case-insensitive values (after stripping ASCII
  whitespace): `1`, `true`, `yes`, `on` enable bypass; unset, empty, `0`,
  `false`, `no`, `off` disable bypass; any other value raises `WioError`
  (exit `2`) so typos fail loudly.
- **A-3**: An explicit non-`pass` record (`fail` or `unknown`) on a
  `judge = "human"` gate in git history is not bypassed by `WIO_AUTO`, so an
  explicit rejection still triggers the normal back-edge.

## Mechanisms

- `wio.env` ([src/wio/env/ports.pyi](../../../../src/wio/env/ports.pyi), which
  declares the `Environment` port): provides a pure helper reading and
  validating `WIO_AUTO` from `Environment.get("WIO_AUTO")` and raising
  `WioError` on invalid values.
- `wio.next` ([state.py](../../../../src/wio/next/state.py) and
  [command.py](../../../../src/wio/next/command.py), which evaluate Work
  readiness and run `wio next`): accepts an `auto: bool = False` option in
  `evaluate_next` and reads `WIO_AUTO` through `Environment` in `NextCommand`.
- `wio.cli.table` ([table.py](../../../../src/wio/cli/table.py), which wires
  `NextCommand`): passes `ProcessEnvironment` into `NextCommand`.
- `wio.context` ([command.py](../../../../src/wio/context/command.py) and
  [guidance.py](../../../../src/wio/context/guidance.py), which compile stage
  bundles and guidance): checks `WIO_AUTO` via `Services.environment` when
  delivering a `judge = "human"` stage so guidance reflects the active bypass.
- `wio.describe.registry`
  ([registry.py](../../../../src/wio/describe/registry.py), which documents
  command invariants offline): updates `next` and `context` invariants to
  document `WIO_AUTO`.

The `WIO_AUTO` value vocabulary, `evaluate_next(..., *, auto: bool = False)`
bypass semantics, preservation of agent gates and non-`pass` records, and
port-only environment access are required; the exact helper function name in
`wio.env` and exact warning or guidance prose in `wio.context` are provisional.

## Constraints

- `wio.next` and `wio.context` must read `WIO_AUTO` exclusively through the
  `wio.env.ports.Environment` port (never `os.environ` directly) and add no new
  cross-component dependencies in [tach.toml](../../../../tach.toml) (which
  enforces package isolation); verified at the Work level by `tach check` and
  unit tests in `tests/unit/env/`, `tests/unit/next/`, and
  `tests/unit/context/`.
- `wio next` must remain strictly read-only and deterministic for any fixed
  `(history, works, config, WIO_AUTO)` input, writing nothing to the working
  tree, git repository, or event log; verified at the Work level by unit tests
  in `tests/unit/next/` and acceptance tests in `tests/acceptance/`.

## Visuals

Before (`1be7443`): `wio.cli.table._next()` constructs `NextCommand(settings,
history, works)` with no `Environment` port, and `evaluate_next(works, records,
config)` always requires `Wio-Judge: human` + `Wio-Result: pass` on every
`judge = "human"` gate.

After (proposed): `wio.cli.table._next()` passes `Environment` into
`NextCommand`, `wio.env` validates `WIO_AUTO` from `Environment`,
`evaluate_next(works, records, config, *, auto=...)` bypasses unconfirmed
`judge = "human"` gates when `auto=True`, and `wio.context` reads the same
`wio.env` helper via `Services.environment` when rendering `judge = "human"`
guidance.

## Acceptance criteria

### **AC-1** `WIO_AUTO` parsing validates enabled, disabled, and invalid values

A pure helper in `wio.env` (signature `auto_mode(environment: Environment) ->
bool`, function name provisional) reads `environment.get("WIO_AUTO")` and
deterministically classifies enabled, disabled, and invalid values.

- **Given** `WIO_AUTO` is unset (`None`), empty (`""`), whitespace-only, or
  case-insensitively `"0"`, `"false"`, `"no"`, or `"off"` (ignoring surrounding
  ASCII whitespace).
- **When** the helper evaluates `environment`.
- **Then** it returns `False`.
- **Given** `WIO_AUTO` is case-insensitively `"1"`, `"true"`, `"yes"`, or
  `"on"` (ignoring surrounding ASCII whitespace).
- **When** the helper evaluates `environment`.
- **Then** it returns `True`.
- **Given** `WIO_AUTO` is set to any other value (such as `"maybe"` or `"2"`).
- **When** the helper evaluates `environment` (during `wio next` or
  `wio context`).
- **Then** it raises `WioError` naming `WIO_AUTO` and the accepted values,
  causing the CLI to exit `2` with empty stdout.

### **AC-2** `wio next` bypasses unconfirmed `judge = "human"` gates under `WIO_AUTO`

`evaluate_next(works: Sequence[WorkSummary], records: Sequence[EffectiveRecord],
config: Config, *, auto: bool = False) -> tuple[NextStep, ...]` and
`NextCommand` bypass unconfirmed `judge = "human"` gates when `auto=True` while
preserving all other readiness, dependency, staleness, and gate rules.

- **Given** a Work whose next pending stage is a `judge = "human"` gate with no
  record in git history (or with a `pass` record judged by `agent`).
- **When** `wio next` runs with `WIO_AUTO` disabled (`auto=False`).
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
- **Given** the same Work with a non-`pass` record (`fail` or `unknown`) as the
  latest record on a `judge = "human"` gate.
- **When** `wio next` runs with `WIO_AUTO` enabled (`auto=True`).
- **Then** the gate is not bypassed and `wio next` triggers the normal
  back-edge (proposing the preceding stage when one exists, or retrying the
  gate when it is the first stage).
- **Given** a Work whose next pending stage is an agent-judged gate
  (`gate = true`, `judge = None`).
- **When** `wio next` runs with `WIO_AUTO` enabled (`auto=True`).
- **Then** the agent-judged gate is not bypassed and `wio next` still proposes
  it for review.
- **When** `WIO_AUTO` is later unset on the same git history (with no
  `Wio-Judge: human` record committed for the bypassed gate).
- **Then** `wio next` again surfaces the unconfirmed `judge = "human"` gate.

### **AC-3** `wio context` and `wio describe` reflect `WIO_AUTO` behavior

Calling `wio context <work> <action> <stage>` on a `judge = "human"` stage
while `WIO_AUTO` is enabled informs the session that the human gate is bypassed
instead of requesting driver confirmation, and `wio describe` documents
`WIO_AUTO`.

- **Given** a `judge = "human"` stage and `WIO_AUTO` enabled.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** the command exits `0`, its stage guidance notes that `WIO_AUTO` is
  active and bypasses human confirmation (without instructing the session to
  record `--judge human`), and no `Wio-Judge: human` trailer is written.
- **Given** a `judge = "human"` stage and `WIO_AUTO` disabled.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** existing human-approval guidance is preserved unchanged.
- **Given** `wio describe next` and `wio describe context` (text and `--json`).
- **When** invoked offline.
- **Then** their invariants document that `WIO_AUTO` bypasses unconfirmed
  `judge = "human"` gates without bypassing agent-judged gates.

## Additional context

- Existing human-gate separation rules live in
  [src/wio/config/README.md](../../../../src/wio/config/README.md) (which
  documents `judge = "human"` gate constraints) and
  [src/wio/next/README.md](../../../../src/wio/next/README.md) (which
  documents how `wio next` evaluates gates and `Wio-Judge`).
