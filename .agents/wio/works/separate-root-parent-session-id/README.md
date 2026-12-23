<!-- wio
id = "ys00ac"
template = "direct"
roots = ["wio"]
depends_on = []
-->

# Separate root vs. parent session id in wio log

## Purpose

Multi-level orchestrators need to distinguish an immediate caller (`parent`)
from the top-level conversation (`root`) in event-log lineage instead of
conflating Antigravity's root id and Codex's parent id into one `parent` field.

## Goals

- `[harnesses.<name>]` accepts an optional `root` variable list, and
  `DEFAULT_HARNESSES["antigravity"]` maps `ANTIGRAVITY_ROOT_CONVERSATION_ID` to
  `root` instead of `parent`.
- `root` propagates independently of `parent` through `SessionIdentity`,
  `Envelope`, `LogSink`, and the version 1 event-log JSON-lines codec while
  historical lines remain readable.
- `wio log show` exposes `root` alongside `parent` in JSON and text output, and
  `wio describe` and repository docs reflect the separated fields.

## Non-Goals

- This Work does not add new environment variable names for Antigravity, Codex,
  or Claude Code beyond the ones already in `DEFAULT_HARNESSES`.
- This Work does not remap `codex`'s `CODEX_SESSION_ID` away from `parent`.
- This Work does not bump the event-log line format version beyond `v = 1` or
  rewrite existing event-log files.
- This Work does not implement native multi-level subagent orchestration.

## Assumptions

None.

## Mechanisms

- [`src/wio/models/config.py`](../../../../src/wio/models/config.py): holds
  `Harness` and `DEFAULT_HARNESSES`, defining the configured session, parent,
  and root variable lists.
- [`src/wio/config/shape.py`](../../../../src/wio/config/shape.py): records
  default source entries for inherited built-in harness fields so
  `wio config show harnesses` reports `session`, `parent`, and `root`.
- [`src/wio/config/log_settings.py`](../../../../src/wio/config/log_settings.py):
  validates `[harnesses.<name>]` variable lists for invalid environment names
  and duplicates.
- [`src/wio/describe/delivery.py`](../../../../src/wio/describe/delivery.py):
  parses `[harnesses.<name>]` best-effort when resolving describe delivery
  settings.
- [`src/wio/log/identify.py`](../../../../src/wio/log/identify.py): defines
  `SessionIdentity` and resolves `harness`, `session`, `parent`, `root`,
  `matches`, and `ids` from the environment.
- [`src/wio/models/events.py`](../../../../src/wio/models/events.py): defines
  `Envelope`, which carries shared recording context onto event-log entries.
- [`src/wio/log/sink.py`](../../../../src/wio/log/sink.py): stamps
  `SessionIdentity` fields onto `Envelope` and appends encoded event lines.
- [`src/wio/formats/event_lines.py`](../../../../src/wio/formats/event_lines.py):
  encodes and decodes version 1 JSON event-log lines with optional omitted
  fields.
- [`src/wio/log/render.py`](../../../../src/wio/log/render.py): formats
  `wio log show` output in both JSON and text forms.

## Constraints

- Existing `v = 1` event-log entries that omit `"root"` continue to decode
  without error or skip-count increments.
- `WIO_*` environment variable merging, `WIO_PREFER_HARNESS` override behavior,
  `WIO_LOG="off"` short-circuiting, and `LogSink`'s non-blocking error
  reporting remain unchanged.
- `claude-code` keeps `parent=()` and `root=()`, and `codex` keeps
  `session=("CODEX_THREAD_ID", "CODEX_SESSION_ID")`,
  `parent=("CODEX_SESSION_ID",)`, and `root=()`.
- No new module boundaries or `.pyi` stubs are introduced; verified by the
  `implementation-review` gate inspecting the diff's added files.

## Acceptance criteria

### AC-1 Distinct `Harness.root` configuration, defaults, and validation

`Harness` exposes an optional `root` tuple alongside `parent`, with
`antigravity`'s root variable moved from `parent` to `root` and validated
identically to `parent`.

Required interface in `src/wio/models/config.py`:

```python
@dataclass(frozen=True)
class Harness:
    session: tuple[str, ...]
    parent: tuple[str, ...] = ()
    root: tuple[str, ...] = ()
```

#### Built-in defaults and `config show`

- **Given** no `[harnesses.*]` override in `.agents/wio/config.toml`
- **When** `DEFAULT_HARNESSES` is inspected or `wio config show harnesses` runs
- **Then** `antigravity` has `session=("ANTIGRAVITY_CONVERSATION_ID",)`,
  `parent=()`, and `root=("ANTIGRAVITY_ROOT_CONVERSATION_ID",)`; `codex` keeps
  `parent=("CODEX_SESSION_ID",)` and `root=()`; `claude-code` keeps `parent=()`
  and `root=()`.

#### Validation of `harnesses.<name>.root`

- **Given** a `[harnesses.<name>]` table with invalid environment variable
  names or duplicate names in `root`
- **When** `wio config check` runs
- **Then** it emits errors at `harnesses.<name>.root` matching the existing
  `harnesses.<name>.parent` diagnostic messages.

#### Best-effort parsing in `describe.delivery`

- **Given** a `[harnesses.<name>]` table read by
  `read_describe_settings(repository, files)` in `src/wio/describe/delivery.py`
- **When** `root` is a list of strings, omitted, or an invalid type (non-list
  or non-string element)
- **Then** a valid `root` list is preserved on `Harness.root`, an omitted `root`
  defaults to `()`, and an invalid `root` rejects that harness entry rather
  than crashing or accepting a wrong type.

### AC-2 Independent `root` and `parent` resolution in `identify`

`SessionIdentity` carries `root: str | None` immediately after `parent`, and
`identify` reads and deduplicates `root` independently of `parent`.

Required interface in `src/wio/log/identify.py`:

```python
@dataclass(frozen=True)
class SessionIdentity:
    harness: str | None
    session: str | None
    parent: str | None
    root: str | None
    matches: tuple[str, ...]
    ids: Mapping[str, str]
```

#### Antigravity subagent records `root` instead of `parent`

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c2"` and
  `ANTIGRAVITY_ROOT_CONVERSATION_ID="c1"`
- **When** `identify` runs with `DEFAULT_HARNESSES`
- **Then** it returns `harness="antigravity"`, `session="c2"`, `parent=None`,
  `root="c1"`, `matches=("antigravity",)`, and both variables recorded in `ids`.

#### `root` equal to `session` is suppressed

- **Given** a harness with `root` configured and the selected `root` value equal
  to `session`
- **When** `identify` runs
- **Then** `identity.root` is `None` while the raw variable stays in `ids`.

#### `root` equal to `parent` stays distinct when both differ from `session`

- **Given** a harness with both `parent` and `root` configured and both set to
  the same value different from `session`
- **When** `identify` runs
- **Then** both `identity.parent` and `identity.root` keep that value.

#### `root` alone does not match a harness

- **Given** only a variable from `harness.root` is set (and no `harness.session`
  variable is set)
- **When** `identify` runs
- **Then** the harness does not match (`harness=None`, `session=None`,
  `parent=None`, `root=None`, `matches=()`), and the root variable is still
  recorded in `ids`.

### AC-3 `Envelope.root` and version 1 event-log line compatibility

`Envelope` carries `root: str | None` immediately after `parent`, `LogSink`
copies `identity.root` onto it, and version 1 event lines store `"root"` as an
optional omitted-when-`None` field.

Required interface in `src/wio/models/events.py`:

```python
@dataclass(frozen=True)
class Envelope:
    time: float
    directory: str
    harness: str | None
    session: str | None
    parent: str | None
    root: str | None
    matches: tuple[str, ...]
    ids: Mapping[str, str]
```

#### Round-trip encoding of present `root`

- **Given** an `Envelope` with `root="r1"` (or `root=""`)
- **When** `encode_line(envelope, event)` encodes it and `decode_lines(text)`
  decodes the resulting line
- **Then** the JSON line keeps `"v": 1`, includes `"root": "r1"` (or
  `"root": ""`), and `decode_lines` restores that exact value.

#### Omission of absent `root`

- **Given** an `Envelope` with `root=None` (or produced by `LogSink` when
  `identity.root` is `None`)
- **When** `encode_line(envelope, event)` encodes it and `decode_lines(text)`
  decodes the resulting line
- **Then** `"root"` is omitted from the JSON line and `decode_lines` restores
  `root=None`.

#### Backward compatibility for historical lines

- **Given** a historical `v = 1` JSON line that has no `"root"` key
- **When** `decode_lines(text)` decodes it
- **Then** it succeeds with `entry.envelope.root is None` and `skipped == 0`.

#### Type refusal for invalid `root`

- **Given** a `v = 1` JSON line whose `"root"` value is not a JSON string (such
  as `null`, an integer, or a list)
- **When** `decode_lines(text)` decodes it
- **Then** the line is rejected and counted in `skipped`.

### AC-4 `wio log show` JSON and text output

`wio log show` exposes `root` alongside `parent` in both JSON and text output.

#### JSON session object

- **Given** a decoded context entry in `wio log show --json`
- **When** the `session` object is rendered
- **Then** its keys are in order `harness`, `session`, `parent`, `root`,
  `matches`, with `"root"` set to the recorded string or `null` when absent.

#### Text session label

- **Given** a resolved harness session with `harness` and `session`
- **When** `wio log show` renders text output
- **Then** it appends `(parent "<p>", root "<r>")` when both `parent` and
  `root` are set, `(parent "<p>")` when only `parent` is set, `(root "<r>")`
  when only `root` is set, and no parenthetical when both are `None`; ambiguous
  and unknown session labels remain unchanged.

### AC-5 `wio describe` and documentation alignment

Built-in CLI reference text and repository documentation describe `root`
separately from `parent` without duplicating details across files.

- **Given** the updated `Harness`, `DEFAULT_HARNESSES`, `SessionIdentity`,
  `Envelope`, `event_lines`, and `log.render` behavior
- **When** `wio describe` (config and log entries),
  [`src/wio/config/README.md`](../../../../src/wio/config/README.md),
  [`src/wio/formats/README.md`](../../../../src/wio/formats/README.md),
  [`src/wio/log/README.md`](../../../../src/wio/log/README.md), and
  [`docs/concepts.md`](../../../../docs/concepts.md) are inspected
- **Then** each covers the `root` behavior belonging to its scope
  (`harnesses.<name>.root` and defaults in config/describe/concepts, `v = 1`
  omission compatibility in formats, `root != session` dedup and rendering in
  log/describe), and none still claims `antigravity` maps
  `ANTIGRAVITY_ROOT_CONVERSATION_ID` to `parent`.

## Additional context

- **Required vs. provisional design:** the field name `root`,
  `DEFAULT_HARNESSES` mappings, `v = 1` omission compatibility,
  `root != session` dedup rule, `wio log show --json` key order, and text
  parenthetical formats are required. Exact helper decomposition inside
  `identify.py`, `event_lines.py`, and `render.py` is provisional.
- **Before and after:** previously `Harness`, `SessionIdentity`, and `Envelope`
  had only `parent`, and `DEFAULT_HARNESSES["antigravity"]` mapped
  `ANTIGRAVITY_ROOT_CONVERSATION_ID` onto `parent` alongside `codex`'s
  `CODEX_SESSION_ID`. After this change, `parent` and `root` are distinct
  optional fields across config, identity resolution, event-log encoding, and
  `wio log show`, with Antigravity mapped to `root` and Codex kept on `parent`.
- **Related follow-up:** accurate multi-level session lineage enables future
  native subagent-per-stage orchestration outside this Work.
