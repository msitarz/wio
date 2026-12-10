# `wio.describe`

`wio.describe` provides the offline, deterministic self-description command
`wio describe [<command>] [--json]`: immutable descriptor models
([models.py](models.py)), a code-derived registry ([registry.py](registry.py)),
text and JSON renderers ([render.py](render.py)), and the CLI command handler
([command.py](command.py)).

The five schema-bearing commands (`config`, `contracts`, `templates`, `rules`,
and `trailers`) expose authoring references alongside their command forms. The
[config model](../models/config.py) supplies field descriptions, open-table
value types, and built-in harnesses. The [shared formats](../formats/README.md)
supply the metadata keys, special tokens, template directives, and trailer keys
used by their owning components. The [schema references](schema_references.py)
add the binding rules and environment controls an agent needs to author and
extend a project using the command output.

The [registry](registry.py) owns the workflow overview and per-command
invariants: together they explain bootstrap, stage progression, state
boundaries, and gate and review behavior without loading a project. The
overview's frozen, tuple-backed workflow entries are rendered in both text and
the additive JSON `workflow` field.
[Workflow tests](../../../tests/unit/describe/test_workflow.py) keep those
descriptions aligned with the supported workflow semantics.

The overview describes actions as project-configured and gates as
result-bearing, with freshness optional and human gates excluding goals, skills
and fresh sessions. It explains the minimal init config and incremental setup,
the loop from next through context, work, trailers and commit back to next, and
the special trailers for unrelated commits and squash merges. It separates
static contracts, progress in git trailers and per-clone event logs, including
the default log location and unconditional recording of set `WIO_*` variables.
It distinguishes review events from committed results and explains that
`WIO_AUTO` bypasses only unconfirmed human gates without forging a human record.
These distinctions let an agent follow the workflow without project access.
The overview also points to `wio describe <command> [--json]` and to the `WIO_*`
controls listed under `wio describe config`.

The authoring references define the bindings an author cannot infer from key
names: stage continuity, action `after` versus `invalidated_by`, hierarchy
modes, root-to-ruleset reachability, ignored contract keys, `--keep` refusals,
template tables and kind resolution, rule file placement, and the `Wio-Work`,
`fold`, and `check` boundaries. The
[authoring gap tests](../../../tests/unit/describe/test_authoring_gaps.py) pin
each statement in the model, the text, and the JSON.

Command descriptions preserve the operational boundaries: init refuses to
overwrite or run outside git; next uses git history, retries failed gates via
the appropriate back-edge, enforces human results and skips unstarted on-demand
actions; context warns about lock drift without blocking and supplies stage
guidance, including automatic human-gate guidance. Log reviews resolve their
commit from history without advancing progress. Trailers enforce gate result
and judge rules, record review events for results or citations, and distinguish
required commit checks from lenient body and range checks. Lock checks report
drift or invalid configuration with distinct exit codes. Keeping these rules in
the descriptions makes each command useful in isolation as well as in the
overview.

## Guarantees

- **Offline and config-free.** The engine version comes from the installed
  distribution metadata. Building and rendering descriptions otherwise use
  the bundled definitions, so the command runs without access to project
  files, git, or the network.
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
  that the descriptor registry and the wired CLI commands match one-to-one.
  It compares each synopsis with the live parsers in both directions,
  including the separately dispatched trailer forms. The comparison covers
  subcommands and default invocations, positional order and arity, and option
  presence, value counts, repetition, and mutual exclusion. CLI changes that
  affect these forms require corresponding descriptor changes.

[The CLI authoring test](../../../tests/acceptance/describe/test_authoring.py)
starts with a fresh repository and uses the five references to extend the
project initialized by `wio init`. The real project validators, lockfile
commands, and commit message check keep the references usable together. The
[determinism scenario](../../../tests/acceptance/describe/test_describe.py)
compares repeated text and single-line JSON output for the overview and every
command outside a repository. The [unit tests](../../../tests/unit/describe/)
cover rendering and reference synchronization at the component boundary.
