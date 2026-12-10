<!-- wio
id = "g1ar6y"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Self-contained wio describe

## Purpose

An agent can learn how to configure and operate wio from `wio describe` alone,
without reading repository files or having its output truncated.

## Goals

- Every `wio describe` form shows a complete, valid example on request.
- A harness receives long `wio describe` output as a file path instead of
  truncated inline text.
- A human at a terminal receives the same output inline, as today.
- The describe output defines the terms it uses but does not explain.
- Antigravity CLI (`agy`) sessions are recognized as a built-in harness, so they
  get file output and their sessions are logged.

## Glossary

- **Harness**: an agent runtime that wio already recognizes through the
  `log.harnesses` session variables, and the same detection that `wio log` uses.
- **Example**: a minimal, self-consistent set of files or command lines that
  passes the matching `check` command.

## Non-Goals

- Rewriting existing `wio describe` sections beyond adding definitions.
- Adding `--json` to `wio context`, `wio init` or `wio lock`.
- Changing what `wio context --output` writes or where it writes it.

## Assumptions

- **A-1**: Harness detection through `log.harnesses` is reliable enough to
  choose between inline and file output.
- **A-2**: Agents can read a file at a printed temporary path.
- **A-3**: `agy` sets `ANTIGRAVITY_CONVERSATION_ID` in every conversation,
  subagents included, and sets no separate plain variable for the parent
  conversation.
- **A-4**: A subagent's parent is only available inside the JSON in
  `ANTIGRAVITY_SOURCE_METADATA` (`rootConversationId`), which a list of variable
  names cannot read.

## Mechanisms

- `wio describe <topic> --example` prints the examples for that topic, and
  `wio describe --example` prints the end-to-end one.
- `wio describe --output [<path>]` follows `wio context --output`: bare
  `--output` writes a temporary file and prints its path, and `<path>` writes
  there.
- The describe renderer chooses file output automatically when a harness is
  detected and neither `--output` nor an explicit inline choice is given.
- A built-in `antigravity` harness joins `claude-code` and `codex` in
  `log.harnesses` with `session = ["ANTIGRAVITY_CONVERSATION_ID"]` and an empty
  `parent`, and config can override it.
- A `--inline` flag forces inline output, and `--output` forces file output, for
  both human and harness callers.

## Constraints

- Human use stays inline by default, with no behaviour change when no harness is
  detected.
- Examples are generated from fixtures that the test suite validates against
  `wio config check`, `wio contracts check`, `wio templates check` and
  `wio rules check`, so they cannot drift.
- `wio describe` stays offline and read-only except for the temporary output
  file.
- The `--json` output of `describe` includes the examples under a stable key
  when `--example` is given.

## Acceptance criteria

### **AC-1** describe --example shows a valid end-to-end example

`wio describe --example` prints a minimal project that covers a config with one
action, two stages and a gate, a template, a contract, a rule and the trailers
produced by a run.

#### Example checks clean

- **Given** the printed files are written into an empty git repository.
- **When** `wio config check`, `wio templates check`, `wio contracts check` and
  `wio rules check` run.
- **Then** each exits 0.

#### Example reaches a ready stage

- **Given** the same repository.
- **When** `wio next` runs.
- **Then** it proposes the first stage of the example action.

### **AC-2** describe <command> --example shows command-specific examples

`wio describe <command> --example` prints examples that exercise that command's
forms and file formats, for every command that has a form or format.

#### Every command has an example

- **Given** each command listed by `wio describe`.
- **When** `wio describe <command> --example` runs.
- **Then** it exits 0 and prints at least one example, or says the command has
  none to show and exits 0.

#### Unknown command is refused

- **Given** a name that is not a command.
- **When** `wio describe <name> --example` runs.
- **Then** it exits 2 with the usage message and prints no example.

### **AC-3** describe fills the documentation gaps named in the review

`wio describe` defines the Work id format and how it is generated, how `after`,
`invalidated_by` and `@dependencies:<action>` select actions in `wio next`, how
`stage_presets` relate to `works.defaults.actions`, how `Wio-Items` ties to
contract item ids and section patterns, and the structure of the `wio next` and
`--json` outputs.

#### Terms are defined

- **Given** the describe output of `config`, `contracts`, `next` and `trailers`.
- **When** it is read without other files.
- **Then** each listed term has a definition in the command that introduces it.

### **AC-4** Harnesses receive long describe output as a file

When a harness is detected, `wio describe` writes the output to a temporary file
and prints only its path, so the output is never truncated by the harness.

#### Harness gets a path

- **Given** a harness session variable is set.
- **When** `wio describe config` runs with neither `--output` nor `--inline`.
- **Then** stdout is one line holding the path of a file containing the full
  output, and the exit code is 0.

#### Human gets inline output

- **Given** no harness session variable is set.
- **When** `wio describe config` runs.
- **Then** the full output is printed to stdout and no file is created.

#### Explicit choice wins

- **Given** a harness is detected.
- **When** `wio describe config --inline` runs.
- **Then** the full output is printed to stdout, and `--output <path>` writes
  the same text to `<path>` instead.

#### Antigravity is a harness

- **Given** `ANTIGRAVITY_CONVERSATION_ID` is set and no other harness variable
  is.
- **When** `wio describe config` runs.
- **Then** stdout is the path of a file with the full output, and
  `wio config show log.harnesses` lists `antigravity` with that session
  variable.

#### Unwritable path fails clearly

- **Given** `--output` names a path that cannot be written.
- **When** `wio describe config --output <path>` runs.
- **Then** it exits 2 with a message naming the path and prints no output.

## Additional context

`wio context --output` already writes a bundle to a temporary file and prints
its path. This Work gives `describe` the same convention and makes it the
default for harness callers, because harness tool output is truncated in the
middle and the middle of `wio describe config` is where the schema lives.
