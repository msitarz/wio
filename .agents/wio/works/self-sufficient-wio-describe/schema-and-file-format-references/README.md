<!-- wio
id = "16qthq"
template = "feature.leaf"
roots = ["wio"]
depends_on = ["kj04wz"]
-->

# Code-derived schema and file-format reference tables

## Purpose

`wio describe` currently attaches code-derived reference tables only to
`config` (where non-dataclass open tables display as opaque `table` and special
tokens and `WIO_*` environment controls are omitted) and `templates`
(directives only, without metadata keys), leaving agents unable to author or
extend valid `config.toml`, template, ruleset, rule, contract, or trailer files
from scratch without external docs.

## Goals

- `wio describe config` displays concrete value types for every open table and
  documents config binding rules, special tokens, human-gate constraints,
  automatic skill directories, built-in harnesses, and `WIO_*` environment
  controls.
- `wio describe` exposes code-derived `ReferenceTable`s for `contracts`,
  `templates`, `rules`, and `trailers` covering on-disk layouts, metadata block
  syntax, allowed keys, reference grammar, and trailer keys.
- Shared schema constants reside in `wio.formats` or `wio.models` so
  `wio.describe` derives its reference tables without importing sibling
  components.

## Non-Goals

- Fixing CLI flag synopses or parser-backed anti-drift tests (owned by
  [fzzxm7](../cli-form-parity-and-anti-drift/README.md)).
- Changing the top-level `wio describe` overview workflow section or
  command-level behavioral invariants (owned by
  [y89xkf](../overview-workflow-and-command-semantics/README.md)).
- Changing any validation rule in `wio.config`, `wio.contracts`,
  `wio.templates`, `wio.rules`, or `wio.trailers`.

## Assumptions

- **A-1**: Moving or exposing shared immutable format constants (such as
  metadata key tuples, exempt commit prefixes, and default skill or rules
  directories) in `wio.formats` or `wio.models` preserves every existing
  component's behavior while preventing literal duplication in `wio.describe`.

## Mechanisms

- `src/wio/describe/registry.py`
  ([registry.py](../../../../../src/wio/describe/registry.py), which builds
  `ReferenceTable`s in `_config_reference` and `_directives_reference`):
  extends `_open_table_entries` to format non-dataclass open-table value types
  and wires code-derived `ReferenceTable`s into `describe_command` for
  `config`, `contracts`, `templates`, `rules`, and `trailers`.
- `src/wio/formats/`
  ([src/wio/formats/README.md](../../../../../src/wio/formats/README.md), which
  holds shared codecs and format grammar): provides shared constants
  (including `wio.formats.rendering.KEYS`, `wio.formats.directives`, metadata
  block delimiters, and any shared key or prefix tuples) imported by both
  components and `wio.describe`.
- `src/wio/models/config.py`
  ([config.py](../../../../../src/wio/models/config.py), which defines the
  `Config` dataclass tree): supplies config field annotations, descriptions,
  and built-in defaults (including `Log().harnesses`).

Formatting concrete open-table value types, attaching reference tables to all
five schema-bearing commands (`config`, `contracts`, `templates`, `rules`,
`trailers`), and sourcing shared constants exclusively from `wio.models` and
`wio.formats` are required; exact `ReferenceTable.title` wording and internal
helper decomposition in `registry.py` are provisional.

## Acceptance criteria

### **AC-1** `wio describe config` formats open-table types, tokens, and env vars

`describe_command("config")` (signature `describe_command(name: str) ->
CommandDescription`) emits concrete value types for non-dataclass open tables
in its `Config schema keys` `ReferenceTable` and attaches reference table(s)
covering config syntax rules, special tokens, built-in defaults, and `WIO_*`
environment controls.

- Non-dataclass `frozendict` entries in `Config schema keys` carry concrete
  `ReferenceEntry.value` strings:
  - `works.defaults.actions` → `table[str, str | list[str]]`
  - `templates.kinds` → `table[str, str]`
  - `stage_presets` → `table[str, list[str]]`
- Dataclass-valued open tables (`actions`, `roots`, `stages`, `rule_presets`,
  `rulesets`, `log.harnesses`) preserve their `<path>.<name>.<field>` entries.
- Reference table(s) on `config` document:
  - `[stages.<name>]` is top-level (not nested under `[actions.<name>]`) and
    binds to actions via `works.defaults.actions`, template `[actions]`, or
    contract `[actions]`.
  - `judge = "human"` forbids `goal`, `skill`, and `session = "fresh"`;
    omitting `judge` on a gate (`gate = true`) yields an agent-judged gate
    (while `gate = false` has no judge); non-human stages require exactly one
    of `goal` or `skill`.
  - `@work` in `stages.<name>.roots`; `@dependencies:<action>` and
    `@descendants:<action>` in `actions.<name>.after` and `invalidated_by`.
  - Automatic skill lookup directories (`.agents/skills` and `.claude/skills`,
    searched after `skills.paths` for `<skill>/SKILL.md`).
  - Built-in log harnesses derived from `Log().harnesses` (`claude-code`,
    `codex`).
  - `WIO_*` control environment variables: `WIO_AUTO` (`1`/`true`/`yes`/`on` vs
    unset/empty/`0`/`false`/`no`/`off`; invalid values exit `2`), `WIO_HOME`
    (absolute path, defaulting to `~/.agents/wio`), `WIO_LOG` (`off` disables
    event logging), and `WIO_PREFER_HARNESS` (harness preference override or
    `none`), noting that set `WIO_*` variables are always recorded in event
    envelopes regardless of `log.record_env_vars`.

### **AC-2** `wio describe contracts` documents metadata, layout, and item ids

`describe_command("contracts")` returns `references: tuple[ReferenceTable, ...]`
sufficient to write and organize valid Work contracts without external docs.

- Covers metadata block forms starting on line 1 (`<!-- wio\n...\n-->` or
  `+++\nwio = 1\n...\n+++`).
- Lists allowed contract metadata keys (`id`, `template`, `roots` including
  `@descendants`, `depends_on`, `[actions]`, `tracks`, `[x]`) and states that
  `id = "none"` is reserved.
- Documents `flat` versus `nesting` directory layout rules (under `nesting`, a
  marked file cannot sit directly in `[works] dir` and each directory holds at
  most one Work; `wio contracts new` defaults to
  `<works.dir>/<slug>/README.md`).
- Explains item and item-id extraction (headings one level below a section, or
  top-level list items when there are none, matching the section's `pattern`).

### **AC-3** `wio describe templates` documents metadata and heading rules

`describe_command("templates")` preserves its code-derived
`Template directives` table in `references: tuple[ReferenceTable, ...]` and
adds a `ReferenceTable` describing template file structure.

- Covers metadata block forms starting on line 1 (`<!-- wio\n...\n-->` or
  `+++\nwio = 1\n...\n+++`).
- Lists allowed template metadata keys (`kind` [required], `shape` [free string,
  such as `leaf` or `parent`], `description`, `[actions]`, `[contract]`) and
  states that `name` is forbidden because the filename without `.md` is the
  template name.
- States that heading directives are read on level-2 (`##`) headings only.

### **AC-4** `wio describe rules` documents layout, schemas, and precedence

`describe_command("rules")` returns `references: tuple[ReferenceTable, ...]`
sufficient to create a ruleset, add rules, and reference them from
`config.toml` and `ruleset.toml`.

- Documents the hardcoded ruleset location `.agents/wio/rules/<ruleset>/` and
  the required `ruleset.toml` manifest file, whose schema keys are optional
  `description`, `[families]` (mapping uppercase family prefixes to topics;
  required for any family used by rule `.md` files), and optional
  `[rule_presets.<name>]` (`rules_include`, `rules_exclude`), noting that an
  empty `ruleset.toml` is valid when no rule files exist yet.
- Documents rule `.md` metadata block forms starting on line 1
  (`<!-- wio\n...\n-->` or `+++\nwio = 1\n...\n+++`) and keys (`code` uppercase
  letters + digits, `name` lowercase hyphenated, optional single-line
  `description`).
- Documents rule reference syntax in `config.toml` (`<ruleset>.<CODE>`,
  `<ruleset>.<FAMILY>`, `<ruleset>.all`, `<ruleset>.<preset>`, bare
  `<config_preset>`, and ruleset aliases) versus `ruleset.toml` (unqualified
  own items only).
- Documents the four-layer selection precedence (`roots` presets → `stage`
  includes/excludes → `rules_always_include` → `rules_always_exclude`).

### **AC-5** `wio describe trailers` documents keys, citations, and exemptions

`describe_command("trailers")` returns `references: tuple[ReferenceTable, ...]`
derived from `wio.formats.rendering.KEYS` and shared trailer constants.

- Lists all six `Wio-*` keys in exact `wio.formats.rendering.KEYS` order
  (`Wio-Work`, `Wio-Action`, `Wio-Stage`, `Wio-Items`, `Wio-Result`,
  `Wio-Judge`) with their value formats, noting that `Wio-Work: none` allows no
  other key.
- Documents `--cite KEY=RESULT` (where `KEY` is an item id or `<ruleset>.<CODE>`
  and `RESULT` is in `gates.results`) and the exempt git commit subject
  prefixes (`Merge `, `Revert `, `Reapply `, `fixup! `, `squash! `).
- A unit test verifies that the rendered trailer key entries stay synchronized
  with `wio.formats.rendering.KEYS` in order.

### **AC-6** Shared schema constants live in `wio.formats` and `wio.models`

Every schema constant referenced by `wio.describe` reference tables is defined
once in `wio.formats` or `wio.models` and imported by both its owning component
and `wio.describe` rather than duplicated as literals in
`src/wio/describe/registry.py`.

- Shared constants moved or exposed in `wio.formats` or `wio.models` cover:
  - automatic skill directories (`.agents/skills`, `.claude/skills`) and
    special reference tokens (`@work`, `@dependencies:`, `@descendants:`,
    `@descendants`, shared with `wio.config`, `wio.contracts`, and `wio.next`),
  - contract metadata keys and reserved id `none` (shared with `wio.contracts`),
  - template metadata keys (shared with `wio.templates`),
  - default rules directory `.agents/wio/rules`, `ruleset.toml` manifest keys,
    and rule metadata keys (shared with `wio.rules`),
  - `wio.formats.rendering.KEYS` and exempt git commit subject prefixes (shared
    with `wio.trailers`),
  - built-in log harnesses from `wio.models.config.Log` (shared with
    `wio.config`).
- Unit tests in `tests/unit/describe/` verify that `wio.describe` reference
  table entries derive from those shared constants and stay synchronized with
  them, and `tach check` confirms `wio.describe` imports no sibling component.

## Additional context

- Parent contract [7hhak8](../README.md) defines the inherited offline,
  determinism, and `tach.toml` constraints.
- Prerequisite Work [kj04wz](../../human-gate-bypass-wio-auto/README.md)
  introduces `WIO_AUTO` and unconditional `WIO_*` event-log recording before
  `16qthq` is delivered.
