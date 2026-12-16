<!-- wio
id = "8wg0g9"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Auto-deliver wio context to file for harnesses

## Purpose

Prevent agent harnesses with tight inline `stdout` limits from truncating
`wio context` bundles and wasting extra turns while keeping inline output and
per-harness thresholds consistent across `wio context` and `wio describe`.

## Goals

- Project owners can override `bundle.size_threshold` per harness under
  `[bundle.harnesses.<name>]` in `.agents/wio/config.toml`.
- Detected harness sessions automatically receive a temporary bundle file path
  from `wio context` when rendered output exceeds the effective threshold, with
  `--inline` available to force `stdout`.
- Both `wio context` and `wio describe` resolve harness detection, preference
  order, ambiguous multi-harness fallback, and per-harness thresholds through
  one shared policy.
- File delivery suppresses `size_warning` on `stderr`, and Antigravity delivery
  guidance drops mandatory `--output`.

## Glossary

- **Configured threshold**: An explicit integer limit from
  `[bundle.harnesses.<name>].size_threshold` or `bundle.size_threshold` in
  `.agents/wio/config.toml` (`None` when neither is set).
- **Effective threshold**: The integer byte limit used for harness auto-delivery
  (`4096` bytes, extending
  [Size threshold](../../../../src/wio/describe/GLOSSARY.md), when no configured
  threshold applies).

## Non-Goals

- Built-in harnesses in `Log.harnesses` do not introduce distinct built-in
  default `size_threshold` values beyond the `4096`-byte fallback.
- `wio context` does not change its existing
  `$TMPDIR/wio/<repo_key>/<bundle.id>.md` file path layout or add a `--json`
  flag.
- `wio next` scheduling and `wio trailers` syntax remain unchanged.

## Assumptions

- **A-1**: `4096` UTF-8 bytes remains safe below the inline `stdout` truncation
  cap of supported harnesses including Antigravity (`~10 KB`), Claude Code, and
  Codex.
- **A-2**: `wio context` remains usable when `TMPDIR` or the system temporary
  directory is writable for harnesses; otherwise callers pass `--output <path>`
  or `--inline`.

## Mechanisms

- **Required config models (`src/wio/models/config.py`)**: `BundleHarness`
  (`size_threshold: int | None = None`) and `Bundle.harnesses`
  (`frozendict[str, BundleHarness]`) represent `[bundle.harnesses.<name>]` in
  `Config`.
- **Required config validation (`src/wio/config/log_settings.py`)**: A config
  check rejects any key in `bundle.harnesses` absent from `log.harnesses` (which
  already merges built-ins and configured harnesses).
- **Provisional shared delivery policy (`src/wio/formats/delivery.py` and
  `src/wio/formats/delivery.pyi`)**: Pure helpers resolve matched harnesses,
  `WIO_PREFER_HARNESS` / `log.prefer_harness` selection, ambiguous multi-harness
  minimums, `auto_threshold` / `explicit_threshold`, and `DeliveryTarget`
  variants over `Bundle`, `Log`, and `Environment.get`.
- **Required `wio context` CLI and handler (`src/wio/context/__init__.py`,
  `src/wio/context/command.py`)**: `ContextSpec` adds `--inline` mutually
  exclusive with `--output`, and `ContextCommand` applies
  `resolve_delivery_target` over full `bundle.text` UTF-8 bytes and suppresses
  `size_warning` on file targets.
- **Required `wio describe` best-effort settings
  (`src/wio/describe/delivery.py`, `src/wio/describe/command.py`)**:
  `read_describe_settings` parses `[bundle.harnesses.<name>].size_threshold` and
  `log.prefer_harness` best-effort alongside `bundle.size_threshold` and feeds
  the shared threshold resolver.
- **Required documentation and workflow rules (`src/wio/describe/registry.py`,
  `src/wio/describe/schema_references.py`, `src/wio/describe/examples.py`,
  `.agents/skills/wio-deliver/SKILL.md`,
  `.agents/rules/antigravity-hygiene.md`)**: Self-description entries document
  `--inline` and `[bundle.harnesses.<name>]`, while Antigravity guidance drops
  mandatory `--output` on `wio context`.

## Constraints

- **Component boundaries**: All cross-component shared delivery logic sits below
  components (`wio.models`, `wio.formats`) so `wio.context` and `wio.describe`
  never import each other, verified by `tach check` (`make lint`).
- **Offline and broken-config resilience**: `wio describe` continues to run
  offline, outside git repositories, and on malformed `.agents/wio/config.toml`
  files without emitting config errors or warnings, falling back to `4096` bytes
  and built-in `Log().harnesses`, verified by the `wio.describe` acceptance
  suite.
- **Zero log writes for `wio describe`**: `wio describe` never writes clone log
  events or `WIO_PREFER_HARNESS` warnings when probing harness variables,
  verified by `tests/acceptance/describe/test_self_contained.py`.
- **Preserved `wio context` warning and event ordering**: Compiler warnings,
  lockfile warnings, inside-worktree `--output <path>` warnings, and gate-read
  warnings retain their relative order, and `record_entry` runs only after
  delivery succeeds, verified by `tests/acceptance/context/test_delivery.py` and
  `tests/unit/context/test_command.py`.
- **Intentional test baseline update**: The requirement in AC-5 to suppress
  `size_warning` on file delivery supersedes the previous `--output` warning
  behavior tested in `tests/acceptance/context/test_delivery.py` and
  `tests/acceptance/context/test_context.py`
  (`test_all_seven_warnings_come_in_exact_order`), which delivery updates to
  match inline-only `size_warning`.

## Visuals

Checked against baseline `26dfaa93`.

```mermaid
flowchart LR
    subgraph Before["Before (26dfaa93)"]
        B_cfg["Bundle.size_threshold only"]
        B_ctx["ContextCommand: --output or stdout (+ size_warning on all targets)"]
        B_desc["wio.describe.delivery: local 4096 + has_harness_session"]
        B_cfg --> B_ctx
        B_cfg --> B_desc
    end

    subgraph After["After (proposed)"]
        A_cfg["Bundle.size_threshold + [NEW] Bundle.harnesses.<name>.size_threshold"]
        A_pol["[NEW] wio.formats.delivery: match harnesses, preference/min threshold, DeliveryTarget"]
        A_ctx["[CHANGED] ContextCommand: --output | --inline, auto-file above threshold, size_warning inline-only"]
        A_desc["[CHANGED] wio.describe.delivery: best-effort parse -> shared threshold & target"]
        A_cfg --> A_pol
        A_pol --> A_ctx
        A_pol --> A_desc
    end
```

## Acceptance criteria

### **AC-1** Per-harness bundle thresholds configure and validate under `[bundle.harnesses.<name>]`

Project configuration accepts per-harness `size_threshold` overrides under
`[bundle.harnesses.<name>]` and rejects unknown harness names during
`wio config check`.

```python
@dataclass(frozen=True)
class BundleHarness:
    size_threshold: int | None = None


@dataclass(frozen=True)
class Bundle:
    separator: str = "\n\n"
    size_threshold: int | None = None
    harnesses: frozendict[str, BundleHarness] = frozendict()
```

#### Valid per-harness override

- **Given** a `.agents/wio/config.toml` declaring
  `[bundle.harnesses.antigravity]` with `size_threshold = 8192` (or `0`, `-1`,
  or an omitted `size_threshold`) or referencing a custom
  `[log.harnesses.custom]` harness.
- **When** `wio config check` runs and the loader builds `Config`.
- **Then** `wio config check` exits `0` and
  `Config.bundle.harnesses[name].size_threshold` holds the exact integer (or
  `None` when omitted).

#### Invalid value or unknown harness name

- **Given** a `.agents/wio/config.toml` setting
  `[bundle.harnesses.antigravity] size_threshold = true` (or `"big"`) or
  declaring `[bundle.harnesses.unknown_tool]`.
- **When** `wio config check` runs.
- **Then** it exits `1`, reporting a shape type error for the non-integer value
  or a check error naming `unknown_tool` under `bundle.harnesses`.

### **AC-2** Shared harness detection and threshold precedence resolve consistently

Both `wio context` and `wio describe` compute `harness_detected`,
`auto_threshold`, and `explicit_threshold` identically from `Bundle`, `Log`, and
`Environment` (provisional internal module path and helper signatures; required
constants, fields, and resolution semantics).

```python
DEFAULT_SIZE_THRESHOLD: int = 4096


@dataclass(frozen=True)
class DeliveryThresholds:
    harness_detected: bool
    auto_threshold: int
    explicit_threshold: int | None


def resolve_delivery_thresholds(
    bundle: Bundle,
    log: Log,
    getenv: Callable[[str], str | None],
) -> DeliveryThresholds: ...
```

#### No harness session active

- **Given** an environment where no variable listed in `harness.session` for any
  entry in `log.harnesses` is set (including empty string checks matching
  `wio.log.identify`).
- **When** `resolve_delivery_thresholds` runs.
- **Then** `harness_detected` is `False`, `explicit_threshold` equals
  `bundle.size_threshold`, and `auto_threshold` equals `bundle.size_threshold`
  if not `None` else `4096`.

#### Single or preference-resolved harness session

- **Given** an environment matching one harness `h` in `log.harnesses`, or
  matching multiple harnesses where `WIO_PREFER_HARNESS` (taking precedence over
  `log.prefer_harness`, with `"none"` clearing preference) selects `h`.
- **When** `resolve_delivery_thresholds` runs.
- **Then** `harness_detected` is `True`, `explicit_threshold` is
  `bundle.harnesses[h].size_threshold` when set (else `bundle.size_threshold`),
  and `auto_threshold` is `explicit_threshold` when not `None` else `4096`.

#### Ambiguous multi-harness session

- **Given** an environment matching two or more harnesses with no resolving
  preference (or `WIO_PREFER_HARNESS = "none"`).
- **When** `resolve_delivery_thresholds` runs.
- **Then** `harness_detected` is `True`, `auto_threshold` is the minimum of
  `(configured_threshold(m) if not None else 4096)` across all matched harnesses
  `m`, and `explicit_threshold` is the minimum of all non-`None`
  `configured_threshold(m)` values across matched harnesses (or `None` when none
  are configured).

#### Best-effort fallback in `wio describe`

- **Given** a call to `wio describe` outside a git repository, without
  `.agents/wio/config.toml`, or with malformed TOML or invalid
  `[bundle.harnesses.<name>]` / `log.prefer_harness` fields.
- **When** `wio describe` resolves delivery settings.
- **Then** valid entries are kept best-effort, invalid fields fall back
  individually to `4096` and built-in `Log().harnesses`, and no config error or
  `WIO_PREFER_HARNESS` warning is written to `stderr`.

### **AC-3** `wio context` auto-delivers for harnesses and supports `--inline`

`wio context <work> <action> <stage> [--output [<path>] | --inline]` writes
rendered bundles exceeding `auto_threshold` to `$TMPDIR` when a harness session
is active unless `--inline` or `--output` overrides delivery.

```python
class ContextSpec:
    def configure(self, parser: ArgumentParser) -> None: ...

    # adds mutually exclusive --output [<path>] and --inline
```

#### Automatic file delivery in a harness session

- **Given** an active harness session, neither `--output` nor `--inline` passed,
  and a compiled bundle whose full
  `len(bundle.text.encode("utf-8")) > auto_threshold`.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** it writes `bundle.text` to `$TMPDIR/wio/<repo_key>/<bundle.id>.md`,
  prints `<path>\n` to `stdout`, and records one `context` event.

#### Inline delivery below threshold or with `--inline`

- **Given** an active harness session with
  `len(bundle.text.encode("utf-8")) <= auto_threshold`, or any bundle size when
  `--inline` is passed.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** it writes `bundle.text` directly to `stdout`, creates no temporary
  bundle file, and records one `context` event.

#### Mutually exclusive flags and write failures

- **Given** `--output` combined with `--inline`, `--output ""`, an unreadable
  `$TMPDIR` during auto-delivery, or an unwritable destination path.
- **When** `wio context` runs.
- **Then** it exits `2` (`error:` naming the path or `$TMPDIR` hint on write
  errors), writes nothing to `stdout`, and records no `context` event.

### **AC-4** `wio describe` honors per-harness thresholds

`wio describe` uses `resolve_delivery_thresholds` so per-harness overrides and
ambiguous multi-harness minimums apply equally to text and JSON descriptions.

#### Per-harness override above or below global threshold

- **Given** an active harness session where
  `[bundle.harnesses.<name>].size_threshold` is higher (or lower) than
  `bundle.size_threshold`.
- **When** `wio describe <command>` or `wio describe --json` runs without
  `--output` or `--inline`.
- **Then** output larger than the harness's effective threshold writes to
  `$TMPDIR/wio/describe/` and prints the path, while output less than or equal
  to the harness's effective threshold prints inline to `stdout`.

### **AC-5** `size_warning` emits only on inline delivery above a configured threshold

`wio context` prints
`warning: Bundle body size (bytes): <size>; threshold (bytes): <threshold>.` on
`stderr` only when delivering inline to `stdout` above an explicit configured
threshold.

#### File delivery suppresses `size_warning`

- **Given** any file delivery target (`--output`, `--output <path>`, or harness
  auto-delivery) and an explicit threshold smaller than `compiled.bundle.size`.
- **When** `wio context` runs.
- **Then** `stderr` omits `size_warning`; compiler and lockfile warnings still
  emit before delivery regardless of write outcome, and inside-worktree
  `--output <path>` and gate-read warnings emit in order when the write succeeds
  (and are omitted if file delivery fails).

#### Inline delivery compares `bundle.size` against `explicit_threshold`

- **Given** an inline delivery target (no harness detected, harness at or below
  `auto_threshold`, or `--inline` override).
- **When** `explicit_threshold` is not `None` and
  `compiled.bundle.size > explicit_threshold`.
- **Then** `stderr` emits
  `warning: Bundle body size (bytes): <size>; threshold (bytes): <explicit_threshold>.`,
  whereas when `explicit_threshold` is `None` (including unconfigured harness
  runs using the `4096` fallback), `stderr` emits no `size_warning`.

### **AC-6** `wio describe` and Antigravity guidance reflect auto-delivery

`wio describe` reference tables, examples, and the Antigravity delivery skill
and hygiene rule reflect automatic `wio context` file delivery, `--inline`, and
`[bundle.harnesses.<name>]`.

#### Self-description coverage

- **Given** `wio describe` calls for `context`, `config`, `describe`, and
  `context --example` in both text and `--json`.
- **When** the commands run.
- **Then** `context` lists `[--output [<path>] | --inline]` and automatic
  harness file delivery, `config` documents
  `bundle.harnesses.<name>.size_threshold` and inline-only `size_warning`,
  `describe` reflects per-harness threshold resolution, and `context --example`
  includes `--inline`.

#### Antigravity worker guidance update

- **Given** [SKILL.md](../../../../.agents/skills/wio-deliver/SKILL.md) and
  [antigravity-hygiene.md](../../../../.agents/rules/antigravity-hygiene.md).
- **When** inspected after delivery.
- **Then** both instruct workers to run `wio context <work> <action> <stage>`
  without mandatory `--output` and to read the printed file path with
  `read_file` when a file path is returned.

## Additional context

- [src/wio/context/command.py](../../../../src/wio/context/command.py) currently
  emits `size_warning` unconditionally and writes `bundle.text` to `stdout`
  unless `--output` is passed, which this Work updates.
- [src/wio/describe/delivery.py](../../../../src/wio/describe/delivery.py) holds
  the existing harness detection and `4096`-byte auto-delivery implementation
  that moves to a shared threshold policy.
- [src/wio/log/identify.py](../../../../src/wio/log/identify.py) defines the
  `WIO_PREFER_HARNESS` and `log.prefer_harness` resolution semantics shared with
  threshold resolution.
- [tests/acceptance/context/test_delivery.py](../../../../tests/acceptance/context/test_delivery.py)
  and
  [tests/acceptance/context/test_context.py](../../../../tests/acceptance/context/test_context.py)
  (`test_all_seven_warnings_come_in_exact_order`) assert the prior `--output`
  `size_warning` behavior and are updated under AC-5.
