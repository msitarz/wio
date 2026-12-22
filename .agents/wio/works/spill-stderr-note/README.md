<!-- wio
id = "awm6he"
template = "direct"
roots = ["wio"]
depends_on = []
-->

# Emit stderr note on harness temp-file spill

## Purpose

When a harness session exceeds the delivery byte threshold without passing
`--output`, printing only a bare temp-file path leaves callers without a cue
explaining why redirection happened, how large the output is, or how to request
inline output.

## Goals

- Both `wio describe` and `wio context` tell callers on `stderr` when automatic
  harness redirection occurred, how many UTF-8 bytes were written, the written
  path, and how to pass `--inline`.
- Explicit file requests (`--output` and `--output <path>`), inline outputs, and
  failed writes emit no spill note, and `stdout` stays strictly `<path>\n` for
  pipelines.
- Shared delivery target resolution keeps `wio describe` and `wio context`
  symmetric while preserving `TempFileTarget()` compatibility and `wio
  describe`'s best-effort no-warning guarantee.

## Non-Goals

- No `--quiet` or opt-out flag is added for the spill note.
- `stdout` format, temp-file paths, and deterministic naming are not changed.
- Inline-only `size_warning` semantics and thresholds are not changed.
- No new module boundaries or `.pyi` stub files are introduced.

## Assumptions

- A-1: `<N>` is the UTF-8 byte length of the rendered text written to disk,
  matching the `output_bytes` value compared against `auto_threshold`.
- A-2: On `wio context`, emitting the spill `note:` right after file delivery
  succeeds (after any inside-worktree warning and before gate-read warnings)
  preserves callers' expected warning order.

## Mechanisms

- [`src/wio/formats/delivery.py`](../../../../src/wio/formats/delivery.py) and
  [`src/wio/formats/delivery.pyi`](../../../../src/wio/formats/delivery.pyi)
  extend `TempFileTarget` with `auto: bool = False` (required additive field)
  and may hold a shared line formatter (provisional name `spill_note`) so both
  commands emit the exact same notice.
- [`src/wio/describe/delivery.py`](../../../../src/wio/describe/delivery.py)
  writes the spill note to `stderr` after `_write_and_report` succeeds when
  `target` is `TempFileTarget(auto=True)`.
- [`src/wio/context/command.py`](../../../../src/wio/context/command.py)
  writes the spill note to `stderr` after `_write_file` succeeds when `target`
  is `TempFileTarget(auto=True)`.
- [`src/wio/describe/registry.py`](../../../../src/wio/describe/registry.py)
  documents the automatic-spill `stderr` note in the affected `describe`,
  `context`, and overview entries.

## Constraints

- The spill note must use the `note:` prefix (not `warning:` or `error:`) so
  warning classifiers and `wio describe`'s best-effort no-warning guarantee
  remain intact; verified by acceptance tests in
  [`test_harness_thresholds.py`](../../../../tests/acceptance/describe/test_harness_thresholds.py)
  and
  [`test_auto_delivery.py`](../../../../tests/acceptance/context/test_auto_delivery.py).
- `stdout` on file delivery must remain strictly `<displayed>\n` with no extra
  text; verified by the same acceptance tests.
- The change must stay deterministic for identical rendered outputs and temp
  paths; verified by unit and acceptance tests comparing repeated runs.

## Acceptance criteria

### AC-1: Auto-spill distinction in shared delivery target resolution

`resolve_delivery_target` marks `TempFileTarget.auto` as `True` only when
automatic harness redirection triggers, while defaulting `auto` to `False` so
existing `TempFileTarget()` callers stay compatible.

Affected interface:

```python
@dataclass(frozen=True)
class TempFileTarget:
    auto: bool = False
```

#### Automatic harness spill sets auto

- Given `inline=False`, `output=False`, `thresholds.harness_detected=True`, and
  `output_bytes > thresholds.auto_threshold`.
- When `resolve_delivery_target` is called.
- Then it returns `TempFileTarget(auto=True)`.

#### Bare `--output` keeps auto false

- Given `inline=False` and `output=None` (whether or not a harness is detected
  or `output_bytes > thresholds.auto_threshold`).
- When `resolve_delivery_target` is called.
- Then it returns `TempFileTarget(auto=False)`.

#### Inline and explicit targets stay unchanged

- Given `inline=True`, `isinstance(output, str)`, or `output=False` with either
  `not thresholds.harness_detected` or
  `output_bytes <= thresholds.auto_threshold`.
- When `resolve_delivery_target` is called.
- Then it returns `InlineTarget()` or `ExplicitFileTarget(path=output)` as
  before, with `TempFileTarget()` equal to `TempFileTarget(auto=False)`.

### AC-2: `wio describe` emits the spill note only on successful automatic spill

When `wio describe` redirects oversized output automatically in a harness
session (in text or `--json`, using either a configured threshold or the
default `4096`-byte fallback), it writes exactly one
`note: wrote <N> bytes to <path> (pass --inline for stdout).\n` line to
`stderr` after the file write succeeds, where `<N>` is the UTF-8 byte length of
the written text and `<path>` matches `stdout`.

#### Describe automatic spill emits note and preserves stdout

- Given an active harness session and a `wio describe` invocation (text or
  `--json`) whose rendered UTF-8 output exceeds `auto_threshold` with neither
  `--output` nor `--inline`.
- When `wio describe` exits `0`.
- Then `stdout` is strictly `<path>\n`, the file exists at `<path>`, and
  `stderr` is strictly
  `note: wrote <N> bytes to <path> (pass --inline for stdout).\n`.

#### Describe bare and explicit `--output` stay silent

- Given `wio describe` invoked with bare `--output` or explicit `--output
  <path>` (even in an active harness session above `auto_threshold`).
- When `wio describe` exits `0`.
- Then `stdout` is strictly `<displayed>\n` and `stderr` is `""`.

#### Describe inline and failed writes emit no spill note

- Given `wio describe` invoked with `--inline`, at or below `auto_threshold`,
  outside a harness session, or failing to resolve `$TMPDIR` or write the file.
- When `wio describe` finishes.
- Then no `note: wrote` line appears on `stderr`, and write failures still exit
  `2` with empty `stdout` and only the `error:` diagnostic.

#### Describe best-effort fallback emits no warning or error lines

- Given an active harness session with invalid `[bundle.harnesses.<name>]` or
  `log.prefer_harness` values and an unknown `WIO_PREFER_HARNESS` override,
  running `wio describe config` (which spills under the default threshold).
- When `wio describe` exits `0`.
- Then `stderr` contains no `warning:` or `error:` lines and contains only the
  single auto-spill `note:` line (or `""` if rendered output stays at or below
  the threshold).

### AC-3: `wio context` emits the spill note only on successful automatic spill

When `wio context` redirects an oversized bundle automatically in a harness
session (using either a configured threshold or the default `4096`-byte
fallback), it writes exactly one
`note: wrote <N> bytes to <path> (pass --inline for stdout).\n` line to
`stderr` after `_write_file` succeeds, where `<N>` is the UTF-8 byte length of
`bundle.text` and `<path>` matches `stdout`, while preserving warning order,
inline-only `size_warning`, and single `context` event logging.

#### Context automatic spill emits note and logs once

- Given an active harness session and a `wio context` invocation whose rendered
  `bundle.text` exceeds `auto_threshold` with neither `--output` nor
  `--inline`.
- When `wio context` exits `0`.
- Then `stdout` is strictly `<path>\n`, the file exists at `<path>`, `stderr`
  contains `note: wrote <N> bytes to <path> (pass --inline for stdout).\n`
  with no `Bundle body size` warning, and exactly one `context` event is logged.

#### Context spill note ordering preserves warning sequence

- Given an auto-spilled gate stage that also has compiler, lockfile, and
  gate-read warnings.
- When `wio context` exits `0`.
- Then `stderr` emits compiler and lockfile warnings first, then the spill
  `note:`, then gate-read warnings.

#### Context bare and explicit `--output` emit no spill note

- Given `wio context` invoked with bare `--output` or explicit `--output <path>`
  (including an inside-worktree path).
- When `wio context` exits `0`.
- Then `stdout` is strictly `<displayed>\n`, no `note: wrote` line appears on
  `stderr`, and existing compiler and inside-worktree warnings remain in order.

#### Context inline and failed writes emit no spill note

- Given `wio context` invoked with `--inline`, at or below `auto_threshold`,
  outside a harness session, or failing to resolve `$TMPDIR` or write the file.
- When `wio context` finishes.
- Then no `note: wrote` line appears on `stderr`, inline `size_warning` behavior
  stays unchanged, and write failures exit `2` with empty `stdout`, the `error:`
  diagnostic (preserving any pre-delivery compiler or lockfile warnings), and no
  logged `context` event.

### AC-4: `wio describe` documents the automatic-spill stderr note

`wio describe` text and `--json` descriptions for `context` and `describe` (and
the overview claim describing automatic harness redirection to `$TMPDIR`) state
that automatic harness spill writes a one-line `note:` to `stderr` reporting the
byte count, path, and `--inline`, while `stdout` holds only the path and bare or
explicit `--output` omit the note.

#### Describe claims match behavior in text and JSON

- Given `wio describe`, `wio describe context`, and `wio describe describe` run
  in both text and `--json` modes.
- When the rendered outputs are inspected.
- Then they accurately describe the `stderr` `note:` on automatic harness spill,
  its `--inline` cue, and that bare/explicit `--output` emit no spill note.

## Additional context

- Before this change, `TempFileTarget` carried no origin flag and both
  `wio describe` and `wio context` left `stderr` silent on automatic harness
  spill; after this change, `TempFileTarget(auto=True)` marks automatic
  redirection and both commands emit one `note:` line on `stderr` after the
  write succeeds, leaving bare `--output`, explicit `--output <path>`, inline
  output, and failure output unchanged.
- Existing tests asserting `result.stderr == ""` on an auto-spilled
  `wio describe config` call live in
  [`tests/acceptance/describe/test_harness_thresholds.py`](../../../../tests/acceptance/describe/test_harness_thresholds.py);
  the `wio context` auto-delivery acceptance tests live in
  [`tests/acceptance/context/test_auto_delivery.py`](../../../../tests/acceptance/context/test_auto_delivery.py).
