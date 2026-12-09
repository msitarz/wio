<!-- wio
id = "ft53c8"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Fix wio describe authoring and reference gaps

## Purpose

Agents reading `wio describe` offline without repository access encounter
undocumented metadata keys, ambiguous ruleset-to-root and action-reference
bindings, and missing subcommand discovery cues, preventing them from authoring
or reasoning about a complete `wio` setup from `wio describe` alone.

## Goals

- Agents inspecting `wio describe` immediately discover
  `wio describe <command> [--json]` and all `WIO_*` environment controls.
- Authors consulting `wio describe` for `config`, `contracts`, `templates`,
  `rules`, and `trailers` obtain exact field semantics, binding rules, file
  layouts, and CLI boundaries without reading source files or existing examples.

## Non-Goals

- Changing runtime validation, configuration loading, contract checking, rule
  selection, or trailer parsing behavior outside `wio.describe`.
- Adding new CLI subcommands, flags, or `--json` field structures beyond the
  existing `EngineDescription`, `CommandDescription`, and `ReferenceTable`
  models.
- Reading repository config, contract, template, or rule files at runtime inside
  `wio describe`.

## Assumptions

- A-1. Existing
  [describe workflow tests](../../../../tests/unit/describe/test_workflow.py)
  and
  [CLI authoring tests](../../../../tests/acceptance/describe/test_authoring.py)
  assert substring presence and structural parity, while
  [config listing tests](../../../../tests/unit/config/test_listing.py) and
  [schema reference unit tests](../../../../tests/unit/describe/test_schema_references.py)
  assert exact equality on `Config` field `metadata["description"]` strings,
  existing `ReferenceEntry.value` tokens, and `trailers` `KEYS` row order, so
  adding rows to `Config authoring` and `ReferenceTable`s, refining
  `ReferenceEntry.description` prose, and expanding `invariants` preserves
  compatibility without changing `wio.models.config`.

## Mechanisms

- [src/wio/describe/registry.py](../../../../src/wio/describe/registry.py),
  which builds `EngineDescription` and `CommandDescription` instances, exposes
  overview workflow guidance, per-command invariants, and `Config` field
  metadata.
- [src/wio/describe/schema_references.py](../../../../src/wio/describe/schema_references.py),
  which builds `ReferenceTable` entries for `config`, `contracts`, `templates`,
  `rules`, and `trailers`, documents metadata keys, layouts, and authoring
  bindings.
- [src/wio/formats/schema.py](../../../../src/wio/formats/schema.py), which
  holds shared schema constants, keeps format tokens synchronized between
  validators and `wio.describe.schema_references`.

## Constraints

- **Offline, deterministic, and dependency-isolated:** `wio describe` must
  continue to run without a repository, git, or network, emit deterministic text
  and single-line JSON with no timestamps, and import no sibling components or
  `wio.cli`, verified locally by `make check` (`tach`,
  [the schema reference unit tests](../../../../tests/unit/describe/test_schema_references.py),
  and
  [the determinism acceptance tests](../../../../tests/acceptance/describe/test_describe.py)).
- **Preserve existing exact-matched interfaces:** Keeping `EngineDescription`,
  `CommandDescription`, `ReferenceTable`, `Config` field descriptions in
  [src/wio/models/config.py](../../../../src/wio/models/config.py), existing
  `ReferenceEntry.value` tokens, and `trailers` `KEYS` row order unchanged is
  required, verified by this Work locally through `make check` running the
  full fast test suite (including
  [config listing tests](../../../../tests/unit/config/test_listing.py),
  [schema reference unit tests](../../../../tests/unit/describe/test_schema_references.py),
  [describe workflow tests](../../../../tests/unit/describe/test_workflow.py),
  and [describe sync tests](../../../../tests/tooling/test_describe_sync.py));
  the exact row grouping and wording of new `Config authoring` and reference
  entries and invariant sentences are provisional until `describe-review`.

## Visuals

Checked against `main` (`8801bdb6`):

- **Before:** `wio describe` lists `describe` only as a single command summary
  without showing `wio describe <command> [--json]` usage or listing all `WIO_*`
  controls; `config` omits how `continuable`, `after` vs. `invalidated_by`,
  `works.hierarchy`, and `rulesets.<name>.root_independent` behave; `contracts`,
  `templates`, `rules`, and `trailers` list keys and options (`tracks`, `x`,
  `[contract]`, `[actions]`, `--keep`, multi-work `Wio-Work`, `fold`, `check`)
  without defining their shapes, bindings, or refusal boundaries.
- **After:** `wio describe` points directly to `wio describe <command> [--json]`
  and `WIO_*` environment controls; `config` clarifies `session` vs.
  `continuable`, `after` vs. `invalidated_by` scoped references, `flat` vs.
  `nesting` hierarchy, and root-to-ruleset reachability; `contracts`,
  `templates`, `rules`, and `trailers` define every listed metadata key,
  rule-file placement and naming, `--keep` refusal rules, single- vs. multi-work
  `Wio-Work` rules, and `fold`/`check` behavior in their `ReferenceTable`
  entries and invariants.

## Acceptance criteria

### **AC-1** Top-level overview guides subcommands and env controls

The top-level `wio describe` output (both text and `--json`) directs readers to
`wio describe <command> [--json]` and surfaces where `WIO_*` environment
controls live while keeping existing exit codes, concepts, and workflow steps
intact.

- `EngineDescription.workflow` (rendered in text and JSON `workflow`) includes
  explicit `wio describe <command> [--json]` usage for obtaining per-command
  forms, invariants, and authoring references.
- The overview either summarizes `WIO_AUTO`, `WIO_HOME`, `WIO_LOG`, and
  `WIO_PREFER_HARNESS` or directs readers to `wio describe config` for the full
  `WIO_*` environment reference, without dropping existing `WIO_HOME` and
  `WIO_AUTO` workflow details.

### **AC-2** `wio describe config` clarifies stage, action, and root rules

`wio describe config` (both text and `--json`) states the exact runtime
semantics and interactions of stage continuity, action reference scopes,
hierarchy mode, and root-to-ruleset reachability.

- `stages.<name>.continuable` guidance in `Config authoring` explains that
  `continuable = false` emits advisory `"do not continue it"` guidance in
  `wio context` even when `session = "any"`, distinct from `session = "fresh"`.
- `actions.<name>.after` and `invalidated_by` guidance in `Config authoring`
  distinguishes proposal ordering (`after`, which refuses unknown `@` scopes and
  rejects same-Work `on_demand` actions whose `completion_ref` is unset, while
  allowing same-Work `on_demand` actions with `completion_ref` set and scoped
  `@dependencies:`/`@descendants:` targets) from staleness invalidation
  (`invalidated_by`, which implies no order and emits a non-blocking note for
  other `@` entries), and states that both accept plain action names,
  `@dependencies:<action>`, and `@descendants:<action>`.
- `works.hierarchy` guidance in `Config authoring` explains that `nesting`
  derives parent-child relationships from subdirectories and enables section
  inheritance and `@descendants`, whereas `flat` treats every Work as a leaf.
- `rulesets.<name>.root_independent` guidance in `Config authoring` states that
  a selected rule applies only when reached by a selected root's `rule_presets`
  or when its ruleset sets `root_independent = true`, and notes the refusal
  boundary that a root's `rule_presets` must not reach a `root_independent =
  true` ruleset (`wio rules check` errors).

### **AC-3** `wio describe contracts` defines keys, actions, roots, and `--keep`

`wio describe contracts` (both text and `--json`) defines every contract
metadata key and command boundary it lists so contracts can be authored and
updated without guesswork.

- Contract metadata references define `tracks` (any exempt non-wio value) and
  `[x]` (exempt non-wio TOML table) as ignored by `wio contracts check`, and
  state that contract `[actions]` maps action names to a stage preset name or a
  list of stage names.
- Contract layout and root references state that `roots = ["@descendants"]`
  unions descendants' roots and that `inherit` section resolution applies to
  ancestor contracts under `works.hierarchy = "nesting"`.
- `contracts skeleton` documentation explains `--keep <key>` carries the named
  key from the existing Work's metadata block and refuses `id`, `template`,
  `depends_on`, and `wio` (exit 2) because the skeleton manages them
  automatically.

### **AC-4** `wio describe templates` defines tables and kind resolution

`wio describe templates` (both text and `--json`) specifies the structure of
template metadata tables and how entry templates resolve during contract
creation.

- Template metadata references define `[contract]` as default contract metadata
  keys copied into generated skeletons (ignoring `id` and `template`) and
  `[actions]` as mapping action names to a stage preset name or a list of stage
  names.
- `templates` documentation notes that `wio contracts new [<kind>]` resolves the
  entry template from `[templates.kinds.<kind>]` when `--template` is omitted.

### **AC-5** `wio describe rules` clarifies discovery, naming, and root binding

`wio describe rules` (both text and `--json`) specifies how rule Markdown files
are discovered and named and how rulesets connect to roots.

- Rules file format references state that rule Markdown files may reside
  anywhere inside `.agents/wio/rules/<ruleset>/`, `ruleset.toml` sits at the
  ruleset root, and `wio rules new` creates `<CODE>-<name>.md` files.
- Rules selection references explain how root `rule_presets` reachability and
  `rulesets.<name>.root_independent = true` filter rules alongside the layer
  precedence
  (`roots presets → stage includes/excludes → rules_always_include → rules_always_exclude`),
  including the error when a root's `rule_presets` reaches a `root_independent`
  ruleset.

### **AC-6** `wio describe trailers` clarifies `Wio-Work`, `fold`, and `check`

`wio describe trailers` (both text and `--json`) states the exact boundaries
between writing, folding, and checking `Wio-*` records.

- `Wio-Work` and command invariants distinguish `wio trailers <work>` (accepts
  one Work id and refuses comma-separated lists) from folded or hand-authored
  multi-work records (`Wio-Work: id1, id2`).
- `fold` forms specify that `fold block <range>` prints folded `Wio-*` record
  paragraphs whereas `fold body <range>` reads a pull request body on stdin and
  appends the folded block at the end.
- `check` invariants contrast `check --require` (fails on missing records
  outside exempt subjects, unknown config names, or rejected `Wio-` lines) with
  plain `check` (validates record shape and warns on unknown config names so
  historical records stay valid).
