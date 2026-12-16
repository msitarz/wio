<!-- wio
id = "rmx453"
template = "feature.leaf"
roots = ["wio", "repo"]
depends_on = []
-->

# Consolidated wio check command

## Purpose

Eliminate redundant `uv run` startups and repeated `.agents/wio/config.toml`
loads across pre-commit hooks, CI, and post-edit checks by validating all
project workflow artifacts in one CLI command.

## Goals

- Developers, hooks, and CI can validate `config`, `templates`, `contracts`,
  `rules`, and `lock` together in one `wio check` process that loads the
  configuration once.
- Callers can restrict `wio check` to one or more named check topics without
  spawning separate `wio <topic> check` processes.
- `wio check` handles invalid configuration files and absent lockfiles cleanly
  while producing deterministic plain-text and JSON diagnostic output.
- Pre-commit hooks in `prek.toml` and post-edit hooks in
  `scripts/post_edit_hook.py` invoke `wio check` instead of separate per-topic
  subprocesses.

## Glossary

- **Check topic**: One of the five repository validation subjects (`config`,
  `templates`, `contracts`, `rules`, or `lock`), distinct from `wio describe`
  documentation topics and `wio rules` rule topics.

## Non-Goals

- Existing standalone `wio config check`, `wio templates check`,
  `wio contracts check`, `wio rules check`, and `wio lock check` subcommands
  keep their current signatures, behavior, and outputs unchanged.
- Forwarding non-blocking (`exit 0`) `wio` check warnings into `PostToolUse`
  hook responses in `scripts/post_edit_hook.py` remains out of scope for this
  Work.
- Extending `Diagnostic` with error codes, topic fields, or suppression
  directives is deferred.

## Assumptions

- **A-1**: Running `wio check` from inside any subdirectory of a git repository
  resolves `.agents/wio/config.toml` from that repository or worktree root,
  matching existing `wio <topic> check` commands.
- **A-2**: Repositories without `.agents/wio/wio.lock` do not require lockfile
  validation during `wio check`.

## Mechanisms

- **Required `wio.check` component (`src/wio/check/` and
  `src/wio/check/ports.pyi`)**: Defines `CheckSpec`, `CheckCommand`, topic
  selection, and consumer-owned checker ports (`CheckTopic`, `ConfigLoader`,
  `TemplatesChecker`, `ContractsChecker`, `RulesChecker`, `LockChecker`) without
  importing sibling components.
- **Provisional `wio.lock` diagnostic helper (`src/wio/lock/api.py` and
  `src/wio/lock/api.pyi`)**: Translates malformed or drifted
  `.agents/wio/wio.lock` entries into `error` `Diagnostic` records while
  returning an empty tuple when `.agents/wio/wio.lock` is absent.
- **Required CLI wiring and module boundaries (`src/wio/cli/table.py` and
  `tach.toml`)**: Adds `"check"` to `Component`, registers
  `component_entry("check", _check)` in `COMMANDS` wiring the five sibling
  checkers into `CheckCommand`, and declares `wio.check` in `tach.toml`.
- **Required self-description updates (`src/wio/describe/registry.py`,
  `src/wio/describe/examples.py`, `src/wio/describe/schema_references.py`)**:
  Registers `wio check` command forms, topic arguments, exit codes, and examples
  so `wio describe` stays aligned with the parser.
- **Required hook integration (`prek.toml` and
  `scripts/post_edit_hook.py`)**: Consolidates `prek.toml` `wio-*` hooks into
  one `wio-check` hook (including `.agents/wio/rules/`) and updates
  `scripts/post_edit_hook.py` to pass each worktree's matched check topics to
  one `wio check <topics...>` subprocess.

## Constraints

- **Component isolation**: `wio.check` imports only `wio.models`,
  `wio.formats`, `wio.io`, `wio.env`, `wio.ports`, and `wio.errors`, never
  importing `wio.config`, `wio.templates`, `wio.contracts`, `wio.rules`, or
  `wio.lock`, verified by `tach check` (`make lint`).
- **Import-light CLI startup**: Importing `wio.check` and calling `describe()`
  plus `CommandSpec.configure` loads no submodule under `wio.check` other than
  `__init__`, verified by `test_every_entry_of_the_real_table_is_import_light`
  in
  [the CLI table integration tests](../../../../tests/integration/cli/test_table.py)
  (`make slow`).
- **Single config load per invocation**: `wio check` invokes the config loader
  at most once per CLI run and passes the resulting `Config` to every downstream
  checker, verified by `wio.check` unit tests.
- **Offline and deterministic output**: `wio check` performs no network calls or
  event-log writes and emits findings sorted by `sort_diagnostics`, verified by
  `wio.check` unit and acceptance tests.
- **Preserved hook test baseline**: Existing assertions in
  [the post-edit hook tests](../../../../tests/tooling/test_post_edit_hook.py)
  that match `uv run wio <topic> check` are updated for batched `wio check`
  invocations while keeping worktree root resolution and harness response
  formatting unchanged.

## Visuals

Checked against baseline `4cd4a86f`.

```mermaid
flowchart LR
    subgraph Before["Before (4cd4a86f)"]
        B_prek["prek.toml: 4 hooks (config, templates, contracts, lock)"]
        B_hook["post_edit_hook.py: 1..4 subprocesses (wio &lt;topic&gt; check)"]
        B_cmds["4..5 separate CLI runs, each loading config.toml"]
        B_prek --> B_cmds
        B_hook --> B_cmds
    end

    subgraph After["After (proposed)"]
        A_prek["[CHANGED] prek.toml: 1 hook (wio-check, adds rules)"]
        A_hook["[CHANGED] post_edit_hook.py: 1 batched wio check &lt;topics...&gt; per root"]
        A_cli["[NEW] wio.check + wio.cli wiring: load config once"]
        A_ports["[NEW] ports -> config, templates, contracts, rules, lock"]
        A_prek --> A_cli
        A_hook --> A_cli
        A_cli --> A_ports
    end
```

## Acceptance criteria

### **AC-1** Default `wio check` validates all five topics in one pass

Running `wio check` without topic arguments loads `.agents/wio/config.toml` once
and runs `config`, `templates`, `contracts`, `rules`, and `lock` checks in a
single process.

`CheckCommand.run(args: Namespace, stdio: Stdio) -> int` aggregates all
`tuple[Diagnostic, ...]` results from every active check topic before exiting:

- Returns `0` when the combined diagnostics contain no item with
  `severity == "error"` (including warnings or notes alone).
- Returns `1` when any check topic emits at least one `error` diagnostic,
  without short-circuiting after the first failing non-config topic.

#### All five checks pass

- **Given** a git repository with valid `.agents/wio/config.toml`, templates,
  contracts, rules, and an up-to-date `.agents/wio/wio.lock`.
- **When** `wio check` runs with no topic arguments.
- **Then** `.agents/wio/config.toml` is loaded once, all five checkers execute,
  `stdout` receives `"All checks pass.\n"`, and the process exits `0`.

#### Errors across multiple topics are collected together

- **Given** a valid `.agents/wio/config.toml` alongside an error in a template
  file and an error in a rule file.
- **When** `wio check` runs with no topic arguments.
- **Then** `stdout` contains diagnostics for both the template and the rule in
  `sort_diagnostics` order, and the process exits `1`.

### **AC-2** Optional positional topics filter which checks run

Callers can run a subset of check topics via `wio check [<topic> ...]`, where
each positional argument belongs to `Literal["config", "templates", "contracts",
"rules", "lock"]` and duplicates are deduplicated in canonical order.

- Selecting any topic in `("templates", "contracts", "rules", "lock")` still
  loads and validates `.agents/wio/config.toml` once to supply `Config` (and
  follows AC-3 if config fails).
- Selecting only `config` loads and validates `.agents/wio/config.toml` without
  running `templates`, `contracts`, `rules`, or `lock`.
- Passing an unknown topic (not in the five valid topic names) fails argument
  parsing with exit code `2`, empty `stdout`, and a usage/choices message on
  `stderr` listing the five valid topics.

#### Subset of topics requested

- **Given** a repository with valid config, a broken template, and a broken
  contract.
- **When** `wio check contracts` runs.
- **Then** the contracts checker runs and reports the contract error, the
  templates, rules, and lock checkers do not run, and the process exits `1`.

#### Duplicate topics are deduplicated

- **Given** a repository with an error in `.agents/wio/rules/`.
- **When** `wio check rules rules` runs.
- **Then** the rules checker runs once and each diagnostic appears once.

### **AC-3** Config errors short-circuit cleanly while missing config exits `2`

When `.agents/wio/config.toml` cannot be validated into a `Config`, `wio check`
separates config diagnostics (`exit 1`) from missing repository or unreadable
config file errors (`exit 2`).

#### Invalid config content stops downstream checks with exit `1`

- **Given** `.agents/wio/config.toml` contains a TOML syntax error, unknown key,
  or config check error alongside invalid templates or contracts.
- **When** `wio check` runs (with or without `--json` or non-`config` topics).
- **Then** `wio check` writes the config diagnostics to `stdout` (or JSON array
  with `--json`), skips `templates`, `contracts`, `rules`, and `lock`, writes
  nothing to `stderr`, and exits `1`.

#### Outside repository or missing config exits `2`

- **Given** a working directory outside a git repository or a repository missing
  `.agents/wio/config.toml`.
- **When** `wio check` runs (with or without `--json`).
- **Then** `ConfigurationError` is reported to `stderr`, `stdout` is empty, and
  the process exits `2`.

### **AC-4** Lockfile checks emit `Diagnostic` findings and skip absent lockfiles

`wio check` validates `.agents/wio/wio.lock` only when that file exists in the
repository, turning lockfile parse errors and snapshot drift into `Diagnostic`
entries without altering `wio lock check`.

- `check_lockfile_diagnostics(root: Path, config: Config, files: FileSystem,
  skills: SkillLookup) -> tuple[Diagnostic, ...]` (or the `LockChecker` port
  adapter) returns `()` when `<root>/.agents/wio/wio.lock` does not exist.
- When `.agents/wio/wio.lock` exists and fails `parse(...)` or fails to decode,
  it returns a `Diagnostic("error", ".agents/wio/wio.lock", <message>)`.
- When `.agents/wio/wio.lock` exists and `diff_snapshots(expected, actual)` is
  non-empty, it returns one `Diagnostic("error", ".agents/wio/wio.lock",
  f"{entry.kind}: {entry.section} {entry.key}")` per `DiffEntry` and
  `wio check` exits `1`.
- Standalone `wio lock check` keeps its existing exit code `1` error message on
  absent `.agents/wio/wio.lock` and its existing plain-text output.

#### Absent lockfile does not fail `wio check`

- **Given** a repository with valid config, templates, contracts, and rules, and
  no `.agents/wio/wio.lock` file.
- **When** `wio check` runs.
- **Then** `wio check` emits no lockfile diagnostic, writes `"All checks
  pass.\n"` (or `[]\n` with `--json`), and exits `0`.

#### Drifted or malformed lockfile fails `wio check`

- **Given** a repository where `.agents/wio/wio.lock` exists and differs from
  the working tree snapshot (or contains invalid TOML).
- **When** `wio check` runs with `--json`.
- **Then** `stdout` is a JSON array containing at least one object with
  `"severity": "error"` and `"where": ".agents/wio/wio.lock"`, and the process
  exits `1`.

### **AC-5** Output uses `render_check` consistently for text and `--json`

`wio check` accepts `--json` and formats all collected diagnostics through
`wio.formats.render_check(diagnostics, as_json=args.json,
passes="All checks pass.")`.

- In text mode (`--json` omitted), empty diagnostics print
  `"All checks pass.\n"`, while any errors, warnings, or notes print one line
  each in `sort_diagnostics` order without the pass banner.
- In JSON mode (`--json` set), `stdout` holds exactly one JSON array of
  `{"severity": ..., "where": ..., "message": ...}` objects (`"[]\n"` when
  empty) and nothing else on `stdout`.

### **AC-6** Pre-commit and post-edit hooks use single-process `wio check`

Both [the pre-commit configuration](../../../../prek.toml) and
[the post-edit hook](../../../../scripts/post_edit_hook.py) call `wio check`
instead of spawning separate `wio <topic> check` processes.

- `prek.toml` replaces `wio-config`, `wio-templates`, `wio-contracts`, and
  `wio-lock` with one `wio-check` hook running `uv run wio check` (with
  `UV_NO_SYNC = "1"`, `UV_OFFLINE = "1"`, `pass_filenames = false`) whenever a
  staged file matches
  `^\.agents/(wio/(config\.toml|wio\.lock|(rules|templates|works)/.*)|skills/.*)$`.
- `scripts/post_edit_hook.py` keeps `_wio_check_targets` root grouping and
  canonical topic ordering (`config`, `rules`, `templates`, `contracts`), and
  runs one `wio check <topics...>` invocation per resolved worktree root
  (preferring `<check_root>/.venv/bin/wio` or `<repo_root>/.venv/bin/wio` via
  `_tool_prefix`, falling back to `["uv", "run", "wio"]`), surfacing `stdout`
  when `returncode == 1`.

#### Multi-topic edit triggers one `wio check` call per root

- **Given** an edit payload modifying both `.agents/wio/config.toml` and
  `.agents/wio/rules/docs/DOC001.md` in the same worktree root.
- **When** `scripts/post_edit_hook.py` processes the payload.
- **Then** it invokes `wio check config rules` once in that worktree root rather
  than calling `wio config check` and `wio rules check` separately.

### **AC-7** `wio describe` documents `wio check` with full parser parity

`wio.describe.registry` registers `wio check` (alongside its forms, `[<topic>
...]`, `--json`, exit codes, and examples) so `wio describe check` succeeds in
text and JSON and
[the describe-sync tests](../../../../tests/tooling/test_describe_sync.py)
pass without exceptions.

## Additional context

- [The CLI table](../../../../src/wio/cli/table.py) lists all `Component`
  entries and adapts sibling components for `context`, `contracts`, and `next`.
- [The lock facade](../../../../src/wio/lock/api.py) already implements
  `check_lockfile`, which emits warning strings for `wio context` when a
  lockfile drifts or fails to parse.
