# `wio.describe`

`wio.describe` provides the offline, deterministic self-description command
`wio describe [<command>] [--example] [--json] [--output [<path>] | --inline]`:
CLI option parsing ([`__init__.py`](__init__.py)), immutable descriptor models
([`models.py`](models.py)), a code-derived registry
([`registry.py`](registry.py)), reference tables
([`schema_references.py`](schema_references.py)), validated examples
([`examples.py`](examples.py), [`examples.pyi`](examples.pyi)), text and JSON
renderers ([`render.py`](render.py)), best-effort harness/file delivery
([`delivery.py`](delivery.py), [`delivery.pyi`](delivery.pyi)), and the CLI
command handler ([`command.py`](command.py)). Terms owned by this package live
in [the `wio.describe` glossary](GLOSSARY.md).

The five authoring-format commands (`config`, `contracts`, `templates`, `rules`,
and `trailers`) expose authoring references alongside their command forms, while
`next` exposes scheduling, staleness, pipeline resolution, and output-shape
references and `describe` exposes `--example`, threshold, and output-override
references. The [config model](../models/config.py) supplies field descriptions,
open-table value types, and built-in harnesses. The
[shared formats](../formats/README.md) supply the metadata keys, special tokens,
template directives, and trailer keys used by their owning components. The
[schema references](schema_references.py) add the binding rules, output shapes,
and environment controls an agent needs to author and operate a project from
`wio describe` alone.

The [registry](registry.py) owns the workflow overview and per-command
invariants: together they explain bootstrap, stage progression, state
boundaries, and gate and review behavior without loading a project. The
overview's frozen, tuple-backed workflow entries are rendered in both text and
the additive JSON `workflow` field.
[Workflow tests](../../../tests/unit/describe/test_workflow.py) keep those
descriptions aligned with the supported workflow semantics.

The overview describes actions as project-configured and gates as
result-bearing, with freshness optional and human gates excluding goals, skills,
and fresh sessions. It explains the minimal init config with default
starter-skill scaffolding (`--no-skills` and Claude skill symlinks) and
incremental setup,
the loop from next through context, work, trailers and commit back to next, and
the special trailers for unrelated commits and squash merges. It separates
static contracts, progress in git trailers and per-clone event logs, including
the default log location and unconditional recording of set `WIO_*` variables.
It distinguishes review events from committed results and explains that
`WIO_AUTO` bypasses only unconfirmed human gates without forging a human record.
These distinctions let an agent follow the workflow without project access.
The overview also points to `wio describe <command> [--json]`, `--example` (with
oversized harness output written to `$TMPDIR/wio/describe/` and a `stderr`
`note:` on automatic spill), and the `WIO_*` controls listed under
`wio describe config`.

The authoring and operational references define bindings an agent cannot infer
from key names alone: stage overrides and resolution, action `after` versus
`invalidated_by` and `@dependencies:<action>`, `stage_presets` versus
`works.defaults.actions`, hierarchy modes, root-to-ruleset reachability,
`ID_ALPHABET`/`ID_LENGTH` Work ids and collision checks, ignored contract keys,
`--keep` refusals, template tables and kind resolution, rule file placement,
`Wio-Pipeline` auto-emission, enforcement, fold preservation, and
recorded-pipeline retired-dependency verification, `Wio-Items` tied to section
`pattern=` item ids, `wio next` text fields and
`NextStep` JSON keys, `describe` delivery controls, and the `Wio-Work`, `fold`,
and `check` boundaries. The
[authoring gap tests](../../../tests/unit/describe/test_authoring_gaps.py) and
[self-contained gap tests](../../../tests/unit/describe/test_self_contained_gaps.py)
pin those definitions in the model, text, and JSON against live source types
and renderers.

Command descriptions preserve the operational boundaries: init refuses to
overwrite any planned target or non-directory parent or run outside git; next
uses git history, retries failed gates via
the appropriate back-edge, enforces human results and skips unstarted on-demand
actions; context warns about lock drift without blocking and supplies stage
guidance, including automatic human-gate guidance, automatic harness file
delivery, and inline-only size warnings. Log reviews resolve their commit from
history without advancing progress. Trailers enforce gate result and judge
rules, record review events for results or citations, and distinguish required
commit checks from lenient body and range checks. Lock checks render
`Diagnostic` output on `stdout` via `render_check` (with `--json` support) and
distinguish synced, missing/unreadable/malformed/drifted, and
invalid-configuration exit codes; standalone topic checks document their clean
pass banners and text-mode unknown-key `wio describe` footers (none on
`wio check`). Keeping these rules in the
descriptions makes each command useful in isolation as well as in the overview.

## Examples and delivery

- **Self-contained examples (`--example`).** [`examples.pyi`](examples.pyi)
  defines the contracts for `ExampleFile`, `DescribeExample`,
  `engine_examples`, and `command_examples`. The engine example carries the full
  project scaffold, while subcommand examples keep only command-specific file
  snippets and point to `wio describe --example` for the shared scaffold.
  [`render.py`](render.py) appends `Examples:` (`File: <path>` fenced blocks)
  in text and `"examples"` in JSON only when `--example` is requested; plain
  `--json` omits `"examples"` to keep `EngineDescription` and
  `CommandDescription` payloads backward compatible. The default inline budget
  targets plain text `--example` output for compact subcommands (`next`,
  `trailers`); `--example --json` may spill past it because JSON serialization
  adds structural key and escaping overhead rather than dropping command
  invariants.
  [Example unit tests](../../../tests/unit/describe/test_examples.py) and
  [self-contained acceptance tests](../../../tests/acceptance/describe/test_self_contained.py)
  verify every snippet against `wio`'s live checks (`config`, `templates`,
  `contracts`, `rules`, `trailers`) and `wio next`.
- **Harness redirection and explicit overrides.** Harnesses truncate long
  inline output, whereas short harness outputs and human callers expect inline
  `stdout` by default. [`__init__.py`](__init__.py) and
  [`command.py`](command.py) delegate CLI flags (`--output [<path>] | --inline`,
  rejecting `--output ""` at parse time) and target selection to the
  [shared delivery policy](../formats/README.md#shared-delivery-policy), while
  [`delivery.pyi`](delivery.pyi) specifies `read_describe_settings` and
  `deliver_output`. Harness outputs strictly greater than the active
  [size threshold](GLOSSARY.md) (including per-harness overrides under
  `[bundle.harnesses.<name>]`, `WIO_PREFER_HARNESS` / top-level
  `prefer_harness`, and
  ambiguous multi-harness minimums across text and JSON) write a deterministic,
  timestamp-free `.txt` or `.json` file under `$TMPDIR/wio/describe/` and print
  only its path, emitting a one-line `note:` on `stderr` via
  [`spill_note`](../formats/delivery.pyi) only after the automatic write
  succeeds (reporting byte count, path, and `--inline`, and using `note:`
  rather than `warning:` or `error:` so the best-effort no-warning guarantee
  below stays intact). Bare `--output`, explicit `--output <path>`, inline
  outputs, outputs at or below the threshold, human callers, and failed writes
  emit no spill note. Failed file or `$TMPDIR` writes fail closed with exit 2
  naming the path and leaving `stdout` empty (covered by
  [delivery unit tests](../../../tests/unit/describe/test_delivery.py),
  [harness threshold acceptance tests](../../../tests/acceptance/describe/test_harness_thresholds.py),
  and
  [self-contained acceptance tests](../../../tests/acceptance/describe/test_self_contained.py)).

## Guarantees

- **Repo-free and broken-config tolerant without logging.** The engine version
  comes from installed distribution metadata, and descriptions build from
  bundled definitions without requiring git, valid project config, or network
  access. When wired with [`DescribeServices`](delivery.pyi) in
  [`wio.cli.table`](../cli/table.py), [`command.py`](command.py) skips config
  reads when `--output` or `--inline` is passed and otherwise calls
  [`read_describe_settings`](delivery.pyi) to parse `bundle.size_threshold`,
  `[bundle.harnesses.<name>].size_threshold`, top-level `[harnesses.<name>]`,
  and top-level `prefer_harness` best-effort per field before calling
  [`resolve_delivery_thresholds`](../formats/delivery.pyi). Valid entries are
  preserved while missing, unreadable, or invalid fields fall back individually
  to `DEFAULT_SIZE_THRESHOLD`, [`DEFAULT_HARNESSES`](../models/config.py), and
  empty `prefer_harness` without emitting config errors or
  `WIO_PREFER_HARNESS` warnings. `wio describe` never writes clone log events
  or mutates the repository.
- **Deterministic output.** Descriptions and examples are frozen dataclasses
  with sorted command lists and no timestamps; text, single-line JSON (via
  `wio.formats.encode_json`), and generated temp-file names under
  `$TMPDIR/wio/describe/` are deterministic and byte-for-byte identical for
  identical installed versions.
- **Lazy CLI wiring.** `wio.cli.table` loads `DescribeCommand` and
  `DescribeServices` lazily so other subcommands pay no startup cost.
- **No sibling or CLI imports.** To keep the [component dependency
  direction](../README.md#dependency-direction) acyclic, `wio.describe` derives
  live reference data from `wio.models` and `wio.formats` and reaches the
  repository, filesystem, environment, and temp directories only through shared
  `wio.io.ports` and `wio.env.ports` ports, without importing sibling components
  or `wio.cli`. Shared schema vocabulary belongs to its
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
starts with a fresh repository and uses the five authoring references to extend
the project initialized by `wio init`. The real project validators, lockfile
commands, and commit message check keep the references usable together. The
[determinism scenario](../../../tests/acceptance/describe/test_describe.py)
compares repeated text and single-line JSON output for the overview and every
command outside a repository. The [unit tests](../../../tests/unit/describe/)
cover rendering, examples, delivery, and reference synchronization at the
component boundary.
