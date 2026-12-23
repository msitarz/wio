<!-- wio
id = "sn4y1x"
template = "direct"
roots = ["wio"]
depends_on = []
-->

# Normalize check commands and `wio lock check`

## Purpose

Make every `wio` check command emit a uniform diagnostic format, exit contract,
and guidance pattern before `v0.1.0` so humans and agents can parse and act on
any check result consistently.

## Goals

- Standalone `wio lock check [--json]` reports missing, unreadable, malformed,
  and drifted lockfiles through `Diagnostic` and `render_check` on `stdout`
  with `--json` support, while `wio check` keeps passing when
  `.agents/wio/wio.lock` is absent.
- All six check commands share one pass-banner grammar (`The <subject>
  pass(es).`, plus `All checks pass.` for `wio check`).
- Unknown-key diagnostics end their opening clause with a period across
  `config`, `rules`, `templates`, and `contracts`, and the standalone
  `templates` and `contracts` checks append a text-mode `wio describe` footer
  matching `config` and `rules`.
- `wio describe` and affected component READMEs reflect the normalized CLI
  contract.

## Non-Goals

- Changing exit codes or silent-when-missing lockfile behavior of `wio check`.
- Adding a text-mode `wio describe` footer to consolidated `wio check`.
- Changing `wio lock` (the write subcommand) output or lockfile snapshot
  format.
- Changing diagnostic sorting, JSON schema (`severity`, `where`, `message`),
  or `wio context` non-blocking lockfile warnings.

## Assumptions

None.

## Mechanisms

- [src/wio/lock/api.py](../../../../src/wio/lock/api.py) and
  [src/wio/lock/api.pyi](../../../../src/wio/lock/api.pyi) (required boundary):
  `check_lockfile_diagnostics` gains an optional keyword-only
  `missing_is_error: bool = False` parameter so `wio lock check` and
  `wio check` share one diagnostic builder.
- [src/wio/lock/\_\_init\_\_.py](../../../../src/wio/lock/__init__.py) and
  [src/wio/lock/command.py](../../../../src/wio/lock/command.py) (required):
  `LockSpec.configure` registers `--json` on `wio lock check`, and
  `LockCommand._check` renders `check_lockfile_diagnostics(...,
  missing_is_error=True)` through `wio.formats.render_check`.
- [src/wio/config/\_\_init\_\_.py](../../../../src/wio/config/__init__.py),
  [src/wio/config/report.py](../../../../src/wio/config/report.py),
  [src/wio/rules/checking.py](../../../../src/wio/rules/checking.py),
  [src/wio/templates/check.py](../../../../src/wio/templates/check.py),
  [src/wio/templates/command.py](../../../../src/wio/templates/command.py),
  [src/wio/contracts/checking.py](../../../../src/wio/contracts/checking.py),
  and [src/wio/check/command.py](../../../../src/wio/check/command.py)
  (required): hold the pass banners, `_CHECK` help text, unknown-key message
  formatting, and optional text-mode `footer` passed to
  `wio.formats.render_check`.
- [src/wio/formats/diagnostics.py](../../../../src/wio/formats/diagnostics.py)
  (existing, unchanged): `render_check` remains the single text/JSON renderer
  for all check commands.
- [src/wio/describe/registry.py](../../../../src/wio/describe/registry.py) and
  [src/wio/lock/README.md](../../../../src/wio/lock/README.md) (required):
  document the normalized `wio lock check [--json]` interface and output.
- Helper structure for detecting `"unknown key "` diagnostics and constructing
  the footer text is provisional and decided during implementation (provided
  `wio.formats.render_check` remains the sole renderer and existing `tach.toml`
  component dependency rules hold).

## Constraints

- **Stream and exit compatibility.** Every check command writes all
  diagnostics, footers, JSON payloads, and clean pass banners to `stdout` with
  empty `stderr`, exits `0` when no `error` diagnostic is present, exits `1`
  when any `error` diagnostic is present, and preserves exit `2` on missing
  repository or invalid/unreadable config for downstream commands (verified by
  unit and acceptance tests under `tests/unit/` and `tests/acceptance/`).
- **Import-light startup.** `src/wio/lock/__init__.py` preserves lazy imports
  so describing and configuring `wio lock` loads no submodule under `wio.lock`
  (verified by the CLI table integration tests under `tests/integration/cli/`).
- **Lazy JSON import.** `wio lock check` imports `json` only when `--json` is
  passed, reusing `wio.formats.render_check` (verified by code inspection and
  CLI unit tests).
- **Component boundary.** `wio.lock`, `wio.config`, `wio.rules`,
  `wio.templates`, `wio.contracts`, and `wio.check` continue to obey
  `tach.toml` dependency direction with no new sibling imports (verified by
  `tach`).

## Acceptance criteria

### AC-1 Standalone `wio lock check` renders `Diagnostic` output and supports `--json`

`wio lock check [--json]` routes missing, unreadable, malformed, drifted, and
clean lockfile states through `check_lockfile_diagnostics` and
`wio.formats.render_check` on `stdout`, while `wio check` keeps ignoring an
absent lockfile.

Affected interface in [src/wio/lock/api.pyi](../../../../src/wio/lock/api.pyi):

```python
def check_lockfile_diagnostics(
    root: Path,
    config: Config,
    files: FileSystem,
    skills: SkillLookup,
    *,
    missing_is_error: bool = False,
) -> tuple[Diagnostic, ...]: ...
```

CLI signature in
[src/wio/lock/\_\_init\_\_.py](../../../../src/wio/lock/__init__.py):

- `wio lock check [--json]` (`--json` defaults to `False`,
  `action="store_true"`).

#### Missing lockfile in standalone `wio lock check`

- **Given** a valid `.agents/wio/config.toml` and no `.agents/wio/wio.lock`.
- **When** `wio lock check` runs (with or without `--json`).
- **Then** `stderr` is empty, exit code is `1`, and `stdout` contains a single
  `error` diagnostic at `.agents/wio/wio.lock` with message
  ``Missing lockfile. Run `wio lock` to generate it.`` (rendered as
  ``error: .agents/wio/wio.lock: Missing lockfile. Run `wio lock` to generate it.\n``
  in text mode, or a one-element JSON array in `--json` mode).

#### Missing lockfile in `wio check`

- **Given** a valid `.agents/wio/config.toml` and no `.agents/wio/wio.lock`.
- **When** `check_lockfile_diagnostics(root, config, files, skills)` is called
  with its default `missing_is_error=False`, or `wio check lock` runs.
- **Then** `check_lockfile_diagnostics` returns `()` and `wio check lock`
  exits `0` with `All checks pass.\n` on `stdout` and empty `stderr`.

#### Malformed or unreadable lockfile

- **Given** an unreadable or invalid `.agents/wio/wio.lock`.
- **When** `wio lock check` runs (with or without `--json`).
- **Then** `stderr` is empty, exit code is `1`, and `stdout` contains one
  `error` diagnostic at `.agents/wio/wio.lock` carrying the read or parse error
  message.

#### Drifted lockfile

- **Given** a valid `.agents/wio/wio.lock` that differs from the working tree.
- **When** `wio lock check` runs (with or without `--json`).
- **Then** `stderr` is empty, exit code is `1`, and `stdout` emits one `error`
  diagnostic per `DiffEntry` at `.agents/wio/wio.lock` with message
  `<kind>: <section> <key>`, sorted by `render_check`.

#### Clean lockfile

- **Given** a `.agents/wio/wio.lock` matching the working tree.
- **When** `wio lock check` runs.
- **Then** `stderr` is empty, exit code is `0`, and `stdout` is
  `The lockfile passes.\n` in text mode or `[]\n` with `--json`.

#### Invalid configuration

- **Given** a missing or invalid `.agents/wio/config.toml`.
- **When** `wio lock check` runs.
- **Then** existing `ConfigurationError` handling applies unchanged (exit `2`).

### AC-2 All check commands share a uniform pass-banner grammar

Every check command prints a consistent sentence in text mode when zero
diagnostics are emitted, and `[]\n` when `--json` is passed.

| Command | Clean text banner |
| --- | --- |
| `wio config check` | `The config passes.` |
| `wio rules check` | `The rules pass.` |
| `wio templates check` | `The templates pass.` |
| `wio contracts check` | `The contracts pass.` |
| `wio lock check` | `The lockfile passes.` |
| `wio check` | `All checks pass.` |

- In `src/wio/config/report.py`, `PASSED` becomes `"The config passes."`
  (replacing `"Config check passed!"`).
- In `src/wio/lock/command.py`, the clean text banner becomes
  `"The lockfile passes."` (replacing `"Lockfile is up to date."`).
- Existing banners for `rules`, `templates`, `contracts`, and `check` are
  preserved.
- Commands with only warnings or notes continue not to print the pass banner.

### AC-3 Unknown-key diagnostics end with a period and emit describe footers

Unknown-key diagnostics in `config`, `rules`, `templates`, and `contracts` end
the opening clause with `.`, and standalone `templates` and `contracts` checks
append a text-mode `wio describe` footer when any diagnostic reports an unknown
key.

| Command | Unknown-key message form | Text-mode footer |
| --- | --- | --- |
| `wio config check` | ``unknown key `<k>` in <noun>.`` (preserved) | ``Run `wio describe config` for valid settings and keys.`` (preserved) |
| `wio rules check` | ``unknown key `<k>`.`` (preserved) | ``Run `wio describe rules` for valid rule and manifest keys.`` (preserved) |
| `wio templates check` | ``unknown key `<k>` in the metadata.`` | ``Run `wio describe templates` for valid metadata keys.`` |
| `wio contracts check` | ``unknown key `<k>` in the metadata.`` | ``Run `wio describe contracts` for valid metadata keys.`` |
| `wio check` | uses the topic messages above | none |

#### Templates or contracts unknown key without suggestion

- **Given** a template or contract containing an unknown metadata key with no
  close match.
- **When** `wio templates check` or `wio contracts check` runs in text mode.
- **Then** the diagnostic message ends with a period
  (``unknown key `<k>` in the metadata.``) and the command prints the matching
  `wio describe` footer as the final line on `stdout`.

#### Templates or contracts unknown key with suggestion

- **Given** a template or contract containing an unknown metadata key close to
  a known key (for example `depend_on` or `descriptions`).
- **When** `wio templates check` or `wio contracts check` runs.
- **Then** the message keeps the single period before `Did you mean`:
  ``unknown key `<k>` in the metadata. Did you mean `<close>`?``.

#### JSON output, clean output, and `wio check`

- **Given** a run with `--json`, a run with no unknown-key diagnostic, or a
  consolidated `wio check` run.
- **When** the command renders its output.
- **Then** no `wio describe` footer is emitted.

### AC-4 `wio describe` and package documentation match the normalized CLI contract

CLI documentation and component READMEs describe the updated `wio lock check`
interface, pass banners, and diagnostic stream behavior.

- `src/wio/describe/registry.py` lists `wio lock check [--json]` under `lock`,
  clarifies that only `wio lock` (write) has no `--json` flag while
  `wio lock check` supports `--json`, and accurately states its `stdout`
  `Diagnostic` / `render_check` output, `The lockfile passes.` / `[]` clean
  output, and exit codes (`0`, `1`, `2`).
- `src/wio/lock/README.md` documents `render_check` output on `stdout`,
  `missing_is_error`, and `--json` support.
- `wio templates` and `wio contracts` READMEs (and `docs/concepts.md` if any
  example is affected) stay consistent with the trailing period and footer
  behavior.

## Additional context

- Before this Work, `wio lock check` was the sole check command bypassing
  `Diagnostic` / `render_check`, splitting errors onto `stderr` and drift onto
  `stdout` without `--json`. After this Work, all six check commands write
  diagnostics, pass banners, and JSON arrays to `stdout` through
  `render_check`.
- Existing unit, integration, tooling, packaging, and acceptance tests
  referencing `"Config check passed!"`, `"Lockfile is up to date."`, old
  `stderr` behavior in `tests/unit/lock/test_lock.py`, or the unpunctuated
  `"unknown key ... in the metadata"` message (without a trailing period or
  footer) will be updated alongside the code changes.
