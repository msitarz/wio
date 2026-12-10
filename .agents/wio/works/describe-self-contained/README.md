<!-- wio
id = "g1ar6y"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Self-contained wio describe

## Purpose

An agent can learn how to configure and operate `wio` from `wio describe`
alone, without reading repository files, hitting stale guidance, or having long
output truncated.

## Goals

- Every `wio describe` command and overview shows complete, valid, semantically
  relevant examples on request, in text or JSON.
- A harness receives long `wio describe` output (exceeding the byte threshold)
  as a temporary file path instead of truncated inline text, even outside a
  repository or when project config has errors.
- A human caller and short harness outputs remain inline by default, with
  explicit `--output [<path>]` and `--inline` overrides.
- `wio describe` defines Work ids, action scheduling and staleness, stage
  presets, `Wio-Items`, and `wio next` output shapes offline, verified against
  live code and checks.

## Glossary

See [the source glossary](../../../../src/wio/GLOSSARY.md) for the shared
definitions of `Harness`, `Harness session`, and `Environment` used here.

- **Example**: a minimal, self-consistent set of commands and/or files that
  passes `wio`'s checks and is verified against live source models.
- **Size threshold**: the UTF-8 byte limit above which a harness caller
  receives `wio describe` output in a file (`bundle.size_threshold` from config
  when readable, otherwise `4096` bytes).

## Non-Goals

- Modifying `wio context --output` path selection, worktree warnings, or
  `bundle.size_threshold` warnings (`bundle.size_threshold` remains `None` by
  default for `wio context`).
- Adding `--json` to `wio context`, `wio init`, or `wio lock`.
- Changing built-in harness definitions in `log.harnesses`.

## Assumptions

- **A-1**: Built-in `Log().harnesses` detection (augmented by config harnesses
  only when `.agents/wio/config.toml` is readable) reliably distinguishes
  harness callers from human callers.
- **A-2**: A `4096`-byte UTF-8 fallback threshold keeps short `wio describe`
  responses inline while redirecting `wio describe config` and `--example`
  outputs before harness truncation occurs.
- **A-3**: `$TMPDIR` or the system temporary directory is writable when
  automatic or bare `--output` file delivery runs.
- **A-4**: Harness agents can read a file at the printed temporary path.

## Mechanisms

- `DescribeSpec` and `_COMMANDS["describe"]` expose
  `wio describe [<command>] [--example] [--json] [--output [<path>] | --inline]`,
  where `--output` and `--inline` are mutually exclusive and empty `--output ""`
  fails at argument parsing like `wio context`.
- `ExampleFile(path: str, content: str)` and `DescribeExample` (`title: str`,
  `commands: tuple[str, ...]`, `files: tuple[ExampleFile, ...]`) supply
  per-command and engine-level examples rendered as labeled `File: <path>`
  fenced blocks in text and included under `"examples"` in JSON only when
  `--example` is passed.
- Best-effort config reading resolves `bundle.size_threshold` (defaulting to
  `4096` bytes when unset, missing, or invalid) and harness detection from
  `Log().harnesses` without requiring a git repository or valid config, writing
  file output under `$TMPDIR/wio/describe/` (`.txt` or `.json`) when triggered.
- Test suites validate every rendered example against `wio config check`,
  `wio templates check`, `wio contracts check`, `wio rules check`,
  `wio trailers check`, and `wio next`, and cross-check `AC-4` reference
  definitions against live source definitions to prevent semantic drift.

## Constraints

- Human callers (`bool(matches)` is false) receive inline output by default,
  preserving existing `wio describe` and `wio describe <command>` text and JSON
  output when `--example` and `--output` are not given.
- `wio describe` never writes clone log events and never requires a git
  repository or valid `.agents/wio/config.toml` to succeed.
- Rendered examples are deterministic, contain no timestamps, and pass live
  validation in automated tests on every run.

## Acceptance criteria

### **AC-1** describe --example shows a valid end-to-end example

`wio describe --example` prints an end-to-end example containing
`File: <relative-path>` blocks for config, template, contract, ruleset, and
rule files plus sample commands and `Wio-*` trailers that pass live `wio`
checks.

#### Example files pass all checks

- **Given** the `File: <path>` blocks printed by `wio describe --example` are
  extracted into an empty git repository.
- **When** `wio config check`, `wio templates check`, `wio contracts check`, and
  `wio rules check` run in that repository.
- **Then** every check exits `0`.

#### Example repository reaches ready stages and valid trailers

- **Given** the extracted example repository with its files committed using the
  example's `Wio-Work: none` or initial Work trailers.
- **When** `wio next` and `wio trailers check` run against the example's
  commands and printed `Wio-*` trailers.
- **Then** `wio next` proposes the example action's first stage (ready for
  `wio context`), and `wio trailers check` exits `0`.

### **AC-2** describe <command> --example shows valid command examples

`wio describe <command> --example` prints at least one semantically relevant
example for every registered command, exercising that command's forms and file
formats, and refuses unknown commands.

#### Every registered command provides valid, drift-checked examples

- **Given** each command returned by `registered_commands()`.
- **When** `wio describe <command> --example` runs.
- **Then** it exits `0`, prints at least one example referencing that command's
  actual `wio <command>` forms and valid syntax, and automated drift tests
  verify that any printed config, template, contract, rule, or trailer snippets
  pass the corresponding `wio ... check` command.

#### Unknown command refusal matches CLI contract

- **Given** a command name `bogus` not in `registered_commands()`.
- **When** `wio describe bogus --example` runs.
- **Then** it exits `2` with
  `error: unknown command 'bogus'; valid commands are: ...` on `stderr` and
  nothing on `stdout`.

### **AC-3** --example --json emits structured examples without breaking plain --json

`wio describe [<command>] --example --json` emits valid single-line JSON with
the `"examples"` schema while keeping plain `wio describe [<command>] --json`
unchanged.

#### Plain --json omits examples

- **Given** `wio describe --json` or `wio describe config --json` runs without
  `--example`.
- **When** the JSON line on `stdout` is parsed.
- **Then** `"examples"` is not present in the JSON object, preserving backward
  compatibility with `EngineDescription` and `CommandDescription`.

#### --example --json includes structured examples

- **Given** `wio describe --example --json` and
  `wio describe <command> --example --json` run.
- **When** the JSON output is parsed.
- **Then** `"examples"` is a non-empty list of objects with keys
  `title: str`, `commands: list[str]`, and
  `files: list[{"path": str, "content": str}]`, matching the text examples.

### **AC-4** describe defines lifecycle, schema, and output shapes offline

`wio describe` defines Work ids, action scheduling and staleness, stage
presets, `Wio-Items`, and `wio next` text/JSON shapes in the `invariants` and
`references` of `config`, `contracts`, `next`, `trailers`, and `describe`,
verified against live source code.

#### Missing terms and output shapes are defined and drift-tested

- **Given** `wio describe` output (text and `--json`) for `config`, `contracts`,
  `next`, `trailers`, and `describe`.
- **When** inspected offline and checked by unit drift tests against
  `ID_ALPHABET`/`ID_LENGTH`, `wio.next.state`, `wio.next.render`, and
  `DescribeSpec`.
- **Then** `contracts` defines the 6-character `ID_ALPHABET` Work id format and
  collision-checked generation; `config` and `next` define how `after`,
  `invalidated_by`, `@dependencies:<action>`, and `stage_presets` vs
  `works.defaults.actions` work; `trailers` and `contracts` define how
  `Wio-Items` ties to section `pattern=` item ids; `next` documents `wio next`
  text fields and `--json` `NextStep` keys; and `describe` documents its
  threshold, `--example`, `--output`, and `--inline` behavior.

### **AC-5** Harnesses receive oversized output as a temp file without failing offline

When a harness is detected and the rendered UTF-8 output exceeds the active
size threshold, `wio describe` writes the output under `$TMPDIR/wio/describe/`
and prints only the file path, while staying inline at or below threshold and
for human callers.

#### Harness receives a file above threshold and inline at or below threshold

- **Given** at least one harness session variable is set (including ambiguous
  multi-harness variables with `WIO_PREFER_HARNESS=none`).
- **When** `wio describe config` (above `4096` bytes) and `wio describe init`
  (at or below `4096` bytes) run with default config, and when
  `bundle.size_threshold` in `.agents/wio/config.toml` is set to `100` vs
  `100000`.
- **Then** outputs strictly greater than the active threshold in UTF-8 bytes
  write a `.txt` (or `.json` with `--json`) file under `$TMPDIR/wio/describe/`
  and print only that one-line path to `stdout`, while outputs `<= threshold`
  print inline to `stdout` without creating a file.

#### Human caller stays inline and bare --output writes a temp file

- **Given** no harness session variable is set.
- **When** `wio describe config` runs without `--output`, and when
  `wio describe config --output` (bare `--output`) runs.
- **Then** the default run prints the full output inline to `stdout` and creates
  no file, while bare `--output` writes the full output under
  `$TMPDIR/wio/describe/` and prints only its path.

#### Explicit flags override and invalid combinations fail exit 2

- **Given** any caller environment.
- **When** `--inline` runs in a harness above threshold, `--output <path>` runs
  (with text, `--json`, or `--example`), `--output` and `--inline` are passed
  together, or `--output ""` is passed.
- **Then** `--inline` prints full output to `stdout`; `--output <path>` writes
  the rendered text or single-line JSON to `<path>` and prints `<path>`; and
  both `--output` + `--inline` and `--output ""` exit `2` on `stderr` without
  writing files or `stdout`.

#### Repo-free, broken-config, and unwritable-path boundaries

- **Given** a working directory outside any git repository, a repository with a
  malformed `.agents/wio/config.toml`, and an unwritable `--output <path>` or
  unwritable `$TMPDIR`.
- **When** `wio describe config` runs outside a repo or with broken config (with
  or without a harness), and when file delivery targets an unwritable path or
  `$TMPDIR`.
- **Then** repo-free and broken-config runs exit `0` using built-in
  `Log().harnesses` and the `4096`-byte fallback threshold, while unwritable
  destination or `$TMPDIR` runs exit `2` with an error naming the path and
  empty `stdout`.

## Additional context

`wio context --output` already writes bundles to a temporary file and prints
its path; `wio describe` adopts the same path-printing delivery for harness
callers whenever rendered output exceeds `bundle.size_threshold` (or `4096`
UTF-8 bytes when unset, outside a repo, or when config is broken), without
needing a git repository.
