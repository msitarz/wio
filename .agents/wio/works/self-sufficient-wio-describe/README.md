<!-- wio
id = "7hhak8"
template = "feature.parent"
roots = ["@descendants"]
depends_on = ["qpwkxp", "kj04wz"]
-->

# Self-sufficient wio describe for agents

## Purpose

`wio describe` currently ships drifted CLI forms, misleading concept summaries,
and missing workflow and file-format references, preventing an agent operating
without external documentation or web search from reliably bootstrapping or
driving a `wio` project.

## Goals

- Every CLI invocation form reported by `wio describe <command>` matches the
  live argument parsers of `wio`, with automated tooling verification
  preventing future drift.
- The top-level `wio describe` overview and command invariants convey project
  bootstrap (`wio init`), the end-to-end workflow loop, state boundaries, gate
  and `WIO_AUTO` rules, and command distinctions accurately without external
  documentation.
- Every schema-bearing `wio describe <command>` exposes code-derived reference
  tables for its file layout, metadata keys, open-table value types, special
  reference tokens, and `WIO_*` environment controls so an agent can author and
  extend valid project files from scratch.

## Glossary

- **Schema-bearing command**: One of the `wio` subcommands whose inputs or
  outputs follow a structured file or trailer format (`config`, `contracts`,
  `templates`, `rules`, `trailers`).

## Non-Goals

- Changing any CLI command's argument parser or runtime behavior outside
  `wio.describe` and its shared metadata constants.
- Introducing network fetches, filesystem inspection, or project-specific
  config reads into `wio describe`.
- Embedding long-form prose tutorials or repository-specific workflow policies
  inside `wio describe`.

## Assumptions

- **A-1**: Adding a `workflow` field to `EngineDescription` (and rendering it
  in both text and `--json` output) is an acceptable additive schema change to
  `wio describe`.
- **A-2**: Placing shared schema constants (such as trailer keys, metadata key
  tuples, exempt commit prefixes, or default rules/skills directories) in
  `wio.formats` or `wio.models` is preferred over adding cross-component
  imports to `wio.describe`.
- **A-3**: Integrated self-sufficiency of `wio describe` is verified in CI by
  deterministic offline tests exercising the described forms and schemas
  against real `wio` commands rather than live LLM calls.
- **A-4**: Prerequisites `qpwkxp` (`wio init`) and `kj04wz` (`WIO_AUTO`
  human-gate bypass and unconditional `WIO_*` event-log recording) are
  delivered and merged into `main` before `7hhak8` or its children are
  delivered.

## Mechanisms

- `wio.describe`
  ([src/wio/describe/README.md](../../../../src/wio/describe/README.md), which
  documents the offline descriptor models, registry, and renderers): owns
  engine overview concepts, workflow steps, command forms, invariants, and
  code-derived reference tables.
- `wio.formats` and `wio.models`
  ([src/wio/README.md](../../../../src/wio/README.md), which defines the shared
  layers below components): expose shared schema constants and type metadata
  that `wio.describe` derives reference tables from without importing sibling
  components.
- `tests/tooling/test_describe_sync.py`
  ([test_describe_sync.py](../../../../tests/tooling/test_describe_sync.py),
  which keeps `wio.describe` synchronized with the CLI table): verifies
  bidirectional parser parity between `wio.cli` and `wio.describe`.
- `tests/acceptance/` ([tests/README.md](../../../../tests/README.md), which
  describes the test pyramid): verifies integrated `wio describe` output across
  text and JSON modes against live `wio` commands.

The three-child outcome split
([fzzxm7](cli-form-parity-and-anti-drift/README.md),
[y89xkf](overview-workflow-and-command-semantics/README.md), and
[16qthq](schema-and-file-format-references/README.md)), the acyclic component
boundary in [tach.toml](../../../../tach.toml) (which enforces package
isolation), and offline deterministic rendering are required; internal helper
layout inside `src/wio/describe/` is provisional.

## Constraints

- `wio.describe` must remain offline and config-free, performing no filesystem,
  git, or network I/O and requiring neither a git repository nor
  `.agents/wio/config.toml`; verified at the Work level by unit tests in
  `tests/unit/describe/` and at the system level by acceptance tests in
  `tests/acceptance/`.
- `wio.describe` text and single-line JSON output must remain deterministic
  with sorted command lists, no timestamps, and a single trailing newline;
  verified at the Work level by unit tests in `tests/unit/describe/` and at
  integration by acceptance tests in `tests/acceptance/`.
- `wio.describe` must preserve the component dependency direction in
  [tach.toml](../../../../tach.toml) (which enforces package isolation): it
  imports no sibling component under `src/wio/` and never imports `wio.cli`,
  deriving shared reference data only from `wio.models` and `wio.formats`;
  verified at the Work level and system level by `tach check` in `make check`.

## Visuals

Checked against `26faea1`. Only affected packages and tooling tests are shown;
proposed modifications are marked `(changed)` and the optional tooling edge for
direct parser inspection is dashed.

### Before (`26faea1`)

```mermaid
flowchart LR
    cli["wio.cli"]
    describe["wio.describe"]
    trailers["wio.trailers"]
    others["wio.config, contracts, templates, rules"]
    formats["wio.formats"]
    models["wio.models"]
    tooling["tests.tooling"]
    cli --> describe
    cli --> trailers
    cli --> others
    describe --> formats
    describe --> models
    trailers --> formats
    trailers --> models
    others --> formats
    others --> models
    tooling --> cli
    tooling --> describe
```

### After (proposed)

```mermaid
flowchart LR
    cli["wio.cli"]
    describe["wio.describe (changed)"]
    trailers["wio.trailers (changed)"]
    others["wio.config, contracts, templates, rules (changed)"]
    formats["wio.formats (changed)"]
    models["wio.models (changed)"]
    tooling["tests.tooling (changed)"]
    cli --> describe
    cli --> trailers
    cli --> others
    describe --> formats
    describe --> models
    trailers --> formats
    trailers --> models
    others --> formats
    others --> models
    tooling --> cli
    tooling --> describe
    tooling -. "new (if direct)" .-> trailers
```

## Acceptance criteria

### **AC-1** Integrated `wio describe` output is accurate and complete

When the child Works ([fzzxm7](cli-form-parity-and-anti-drift/README.md),
[y89xkf](overview-workflow-and-command-semantics/README.md), and
[16qthq](schema-and-file-format-references/README.md)) are integrated after
`qpwkxp` and `kj04wz` are delivered, `wio describe` and `wio describe
<command>` together expose consistent bootstrap guidance, workflow semantics,
behavioral invariants, and file-format references that validate end-to-end
against real `wio` commands (building on the CLI form parity owned by
[fzzxm7](cli-form-parity-and-anti-drift/README.md)).

#### Fresh repository self-sufficiency and determinism

- **Given** a fresh repository with no pre-existing `.agents/wio/` files.
- **When** `wio describe` and `wio describe <command>` run in both text and
  `--json` modes for every registered command.
- **Then** the overview concepts and workflow steps agree with every
  per-command form, invariant, and reference table (including `wio init`
  bootstrap, gate session/judge constraints, `WIO_AUTO` human-gate bypass,
  unconditional `WIO_*` event-log recording, and `log review` versus
  `trailers --result`).
- **And** a project bootstrapped with `wio init` and extended strictly from the
  file layouts, metadata keys, and special tokens documented by `wio describe
  config`, `contracts`, `templates`, `rules`, and `trailers` passes `wio config
  check`, `wio rules check`, `wio templates check`, `wio contracts check`, and
  `wio lock` / `wio lock check` with exit code `0`, and a commit message built
  from `wio trailers` using the described forms passes
  `wio trailers check --require` with exit code `0`.
- **And** repeated invocations produce byte-for-byte identical text and
  single-line JSON output outside any git repository.

### **AC-2** Promoted `wio.describe` documentation records expanded guarantees

After integration,
[src/wio/describe/README.md](../../../../src/wio/describe/README.md) documents
the workflow overview, code-derived reference sources across `wio.models` and
`wio.formats`, and the parser-backed anti-drift test in
[test_describe_sync.py](../../../../tests/tooling/test_describe_sync.py) so
future CLI or schema changes preserve parity.

## Additional context

- Existing `wio` terminology is defined in
  [GLOSSARY.md](../../../../GLOSSARY.md), which establishes canonical names
  shared across code, docs, and contracts.
- Prerequisite Work
  [qpwkxp](../minimal-project-initialization-wio-init/README.md) defines
  `wio init` and registers it in `wio.describe`, and prerequisite Work
  [kj04wz](../human-gate-bypass-wio-auto/README.md) defines `WIO_AUTO`
  human-gate bypass and unconditional `WIO_*` event-log recording.
