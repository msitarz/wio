<!-- wio
id = "fzzxm7"
template = "feature.leaf"
roots = ["wio"]
depends_on = ["qpwkxp"]
-->

# CLI form parity and parser-backed anti-drift checks

## Purpose

Several `CommandForm.usage` synopses in `wio.describe` currently list
nonexistent flags, omit required subcommands, or omit real options, causing
agents that follow `wio describe <command>` literally to hit usage errors (exit
code `2`) or miss supported capabilities.

## Goals

- Every `CommandForm` in `wio.describe.registry` matches the exact subcommands,
  positional arguments, repeatable options, and `--json` support of the live
  CLI parsers across all registered commands (including `init`).
- Automated tooling tests in `tests/tooling/test_describe_sync.py` fail
  whenever any registered command's described forms diverge from its live
  argparse parser in either direction.

## Non-Goals

- Changing any CLI subcommand's actual argparse flags, positional arguments, or
  runtime behavior.
- Updating engine overview concepts, workflow steps, or non-CLI behavioral
  invariants (owned by
  [y89xkf](../overview-workflow-and-command-semantics/README.md)).
- Adding file-format or config-schema `ReferenceTable`s (owned by
  [16qthq](../schema-and-file-format-references/README.md)).

## Assumptions

- **A-1**: Inspecting the four `REMAINDER`-dispatched `wio.trailers` form
  parsers (`configure_write`, `configure_check`, `configure_fold`,
  `configure_nowork`) from `tests/tooling/test_describe_sync.py` via an
  explicit `tach.toml` dependency on `wio.trailers` (or a read-only parser
  helper in `wio.cli`) is acceptable.

## Mechanisms

- `src/wio/describe/registry.py`
  ([registry.py](../../../../../src/wio/describe/registry.py), which defines
  `_COMMANDS`): updates every drifted or incomplete `CommandForm` synopsis and
  summary across all 11 registered commands (including `init` delivered by
  `qpwkxp`).
- `tests/tooling/test_describe_sync.py`
  ([test_describe_sync.py](../../../../../tests/tooling/test_describe_sync.py),
  which enforces descriptor-to-CLI synchronization): parses every
  `CommandForm.usage` and compares its subcommands and option flags
  bidirectionally against `wio.cli.dispatch.build_parser(COMMANDS)` and the
  four `wio.trailers` form parsers.
- `tach.toml` ([tach.toml](../../../../../tach.toml), which enforces package
  dependency boundaries): declares any new `tests.tooling` dependency if
  `wio.trailers` form parsers are imported directly.

Exact CLI parity across all 11 commands and bidirectional parser-sync test
enforcement are required; the helper functions used inside
`tests/tooling/test_describe_sync.py` to extract subcommands and flags from
`argparse.ArgumentParser` and `CommandForm.usage` are provisional.

## Constraints

- Any new test-only import needed by `tests/tooling/test_describe_sync.py` to
  inspect `wio.trailers` form parsers must be declared in
  [tach.toml](../../../../../tach.toml) (which enforces package isolation)
  without adding any import from `wio.describe` to `wio.cli` or any sibling
  component; verified at the Work level by `tach check`.

## Acceptance criteria

### **AC-1** Drifted CLI forms in `contracts`, `log`, and `trailers` match code

Calling `describe_command(name: str) -> CommandDescription` for `contracts`,
`log`, and `trailers` returns `CommandForm` synopses whose subcommands,
positional arguments, and options match the live argparse parsers without
nonexistent flags or swapped arguments.

- **`contracts`**
  ([contracts/\_\_init\_\_.py](../../../../../src/wio/contracts/__init__.py),
  which configures `wio contracts` subparsers):
  - `contracts skeleton` is documented as
    `wio contracts skeleton <template> --work <id> [--keep <key>]...`
    (positional `<template>`, required `--work <id>`, repeatable `--keep`).
  - `contracts new` documents that at least one of `--title <text>`,
    `--slug <slug>`, or `--path <path>` is required, that `--title` combines
    with `--slug` or `--path` while `--path` excludes `--slug` (and `--parent`
    under `nesting`), that `--root <name>` is repeatable, and that `--parent
    <id>` applies under `nesting`.
- **`log`** ([log/\_\_init\_\_.py](../../../../../src/wio/log/__init__.py),
  which configures `wio log` subparsers):
  - `log show` is documented as `wio log show [<work>] [--json]` (positional
    `<work>`, not `--work`).
  - `log review` removes nonexistent `--reviewed`, uses repeatable
    `--cite <KEY=RESULT>`, and adds `--json`:

    ```text
    wio log review <work> <action> <stage> --result <r> [--judge <j>] [--cite <KEY=RESULT>]... [--json]
    ```

- **`trailers`** ([trailers/write.py](../../../../../src/wio/trailers/write.py),
  [trailers/check.py](../../../../../src/wio/trailers/check.py), and
  [trailers/fold.py](../../../../../src/wio/trailers/fold.py), which configure
  the `wio trailers` form parsers):
  - The write form removes nonexistent `--reviewed` and uses repeatable
    `--cite <KEY=RESULT>`:

    ```text
    wio trailers <work> <action> <stage> [--items <ids>] [--result <r>] [--judge <j>] [--cite <KEY=RESULT>]...
    ```

  - `trailers check` is documented as
    `wio trailers check [--require] [--ref-range <range>] [<path>]` (removing
    nonexistent `--body` and `--range`, and noting stdin/`-` default and mutual
    exclusion of `--require`/`--ref-range` and `<path>`/`--ref-range`).
  - `trailers fold` documents both required subcommands
    `wio trailers fold block <range>` and `wio trailers fold body <range>`.

### **AC-2** Incomplete CLI forms expose all real flags and `--json` boundaries

Calling `describe_command(name: str) -> CommandDescription` for `rules`,
`context`, `init`, `lock`, and `trailers` documents every supported CLI option
and explicitly states where `--json` is not supported or where an option
accepts a bare form.

- **`rules`**
  ([rules/\_\_init\_\_.py](../../../../../src/wio/rules/__init__.py), which
  configures `wio rules` subparsers): `rules list` documents all real options
  and the mutual exclusion of `--root`, `--path`, and `--work`:

  ```text
  wio rules list [--root <name> | --path <file> | --work <id>] [--stage <name>] [--not-selected] [--explain] [--json] [<reference> ...]
  ```

- **`context`**
  ([context/\_\_init\_\_.py](../../../../../src/wio/context/__init__.py), which
  configures `wio context`): clarifies that bare `--output` writes to a
  temporary file and prints its path while `--output <path>` writes to `<path>`,
  and notes that `context` has no `--json` flag.
- **`init`**, **`lock`**, and **`trailers`**: `init` documents bare `wio init`,
  and all three state explicitly that they provide no `--json` flag.

### **AC-3** Parser-backed anti-drift checks enforce bidirectional parity

`tests/tooling/test_describe_sync.py` programmatically compares every
`CommandForm.usage` in `wio.describe` against `build_parser(COMMANDS)` (across
all 11 registered commands including `init`) and the four `wio.trailers` form
parsers (`configure_write`, `configure_check`, `configure_fold`,
`configure_nowork`), catching both undocumented real options and documented
nonexistent options or subcommands.

#### Documented flag or subcommand absent from live parser

- **Given** a `CommandDescription` whose `CommandForm.usage` names an option
  flag (such as `--reviewed`, `--body`, `--range`, or `--json` on `init`) or
  subcommand not registered on the live argparse parser, or omits a required
  subcommand (such as `fold block` / `fold body`).
- **When** the tooling sync test runs.
- **Then** the test fails with a message naming the command and the mismatched
  subcommand or flag.

#### Live parser flag or subcommand missing from `wio.describe`

- **Given** a live argparse parser that registers a subcommand or option flag
  (excluding `-h`/`--help`) missing from the command's `CommandForm`s (such as
  `--not-selected` or `--explain` on `rules list`).
- **When** the tooling sync test runs.
- **Then** the test fails with a message naming the command and the
  undocumented subcommand or flag.

#### Synchronized registry passes tooling check

- **Given** the updated registry of `AC-1` and `AC-2`.
- **When** `pytest tests/tooling/test_describe_sync.py` runs.
- **Then** all sync checks pass with exit code `0`.

## Additional context

- Parent contract [7hhak8](../README.md) defines the inherited offline,
  determinism, and `tach.toml` constraints.
- Prerequisite Work
  [qpwkxp](../../minimal-project-initialization-wio-init/README.md) introduces
  `wio init` before `fzzxm7` is delivered.
