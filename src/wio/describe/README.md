# `wio.describe`

`wio.describe` provides the offline, deterministic self-description command
`wio describe [<command>] [--json]`: immutable descriptor models
([models.py](models.py)), a code-derived registry ([registry.py](registry.py)),
text and JSON renderers ([render.py](render.py)), and the CLI command handler
([command.py](command.py)).

The five schema-bearing commands (`config`, `contracts`, `templates`, `rules`,
and `trailers`) expose authoring references alongside their command forms. The
[schema references](schema_references.py) describe file formats and binding
rules; the registry derives config field types and template directives from
their shared definitions. These references let an agent author the formats
without consulting external documentation.

The [registry](registry.py) owns the workflow overview and per-command
invariants: together they explain bootstrap, stage progression, state
boundaries, and gate and review behavior without loading a project. The
overview's frozen, tuple-backed workflow entries are rendered in both text and
the additive JSON `workflow` field.
[Workflow tests](../../../tests/unit/describe/test_workflow.py) keep those
descriptions aligned with the supported workflow semantics.

## Guarantees

- **Offline and config-free.** Building and rendering engine or command
  descriptions performs no filesystem, git, or network I/O and requires neither
  a git repository nor `.agents/wio/config.toml`.
- **Deterministic output.** Descriptions are frozen dataclasses with sorted
  command lists and no timestamps; text and single-line JSON (via
  `wio.formats.encode_json`) end in a single newline and are byte-for-byte
  identical for identical installed versions.
- **Lazy CLI wiring.** `wio.cli.table` loads `DescribeCommand` lazily so other
  subcommands pay no startup cost.
- **No sibling or CLI imports.** To keep the [component dependency
  direction](../README.md#dependency-direction) acyclic, `wio.describe` derives
  live reference data from `wio.models` and `wio.formats`, without importing
  sibling components or `wio.cli`. Shared schema vocabulary belongs to its
  [format owner](../formats/schema.py) so the component and the reference use
  the same constants.
- **Reference synchronization.** The
  [schema reference tests](../../../tests/unit/describe/test_schema_references.py)
  keep the tables aligned with shared constants, including trailer key order, so
  format changes reach the authoring references.
- **Anti-drift sync.**
  [test_describe_sync.py](../../../tests/tooling/test_describe_sync.py) enforces
  that the descriptor registry stays one-to-one with `wio.cli.table.Component`
  and covers every entry in `wio.cli.table.COMMANDS`. It compares described
  subcommands and flags in both directions with the live CLI parsers, including
  the separately dispatched trailer form parsers. Synopses also describe the
  positional arguments, repeatable options and JSON support of each form so
  agents can use them to construct valid commands.

The [describe acceptance tests](../../../tests/acceptance/describe/) exercise
offline and deterministic output through the CLI; the
[unit tests](../../../tests/unit/describe/) cover the same guarantees at the
component boundary.
