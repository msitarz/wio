<!-- wio
id = "at27qe"
template = "feature.leaf"
roots = ["wio", "repo"]
depends_on = []
-->

# Promote harnesses and prefer_harness to top-level config

## Purpose

Harness definitions and preference order are consumed across config validation,
`wio context`, `wio next`, `wio describe`, `wio init`, and `wio log`, so keeping
them under `[log]` misrepresents their scope and blocks future harness-scoped
configuration before v0.1.

## Goals

- Projects declare harness definitions under top-level `[harnesses.<name>]` and
  tie-breaking preference under top-level `prefer_harness`, leaving `[log]`
  scoped solely to event-log settings (`record_env_vars`).
- Config inspection (`wio config list` / `show`), config validation
  (`wio config check`), best-effort `wio describe` delivery, and all runtime
  harness consumers read harness definitions and preference from the promoted
  top-level keys with unchanged runtime behavior.
- Shared harness-resolution boundaries (`wio.formats.delivery` and
  `wio.describe.delivery`) decouple from `Log` so non-log components depend only
  on harness settings.
- Legacy `[log.harnesses]` and `[log] prefer_harness` keys are removed from the
  schema and rejected by `wio config check` as unknown keys in `[log]`.
- Self-documentation (`wio describe`) and repository documentation accurately
  describe top-level `[harnesses.<name>]`, `prefer_harness`, and the narrowed
  `[log]` table.

## Non-Goals

- Adding new fields to `Harness` (such as separating `root` and `parent` session
  variables) is out of scope.
- Introducing per-harness rule selection, per-harness stage defaults, or a
  `--harness` CLI override flag is out of scope.
- Providing backward-compatibility aliases, automatic migration, or soft
  deprecation warnings for `[log.harnesses]` or `[log] prefer_harness` is out of
  scope.
- Changing `$WIO_PREFER_HARNESS` semantics, `[bundle.harnesses.<name>]` or
  `[stages.<name>.harnesses.<name>]` key paths, event-log JSONL schemas, or
  `wio init` starter files is out of scope.

## Assumptions

- **A-1:** The standard `unknown_key` diagnostic emitted by `wio.config.shape`
  for `[log] harnesses` and `[log] prefer_harness` (which names the top level of
  the config) provides sufficient migration guidance without a custom
  deprecation message.
- **A-2:** No external callers outside `wio`'s own components and test suite
  import `wio.formats.delivery`, `wio.describe.delivery`, `wio.log.identify`, or
  `LogSink` directly as a stable Python API.

## Mechanisms

- [`Config`, `Harness`, and `Log`](../../../../src/wio/models/config.py) define
  the immutable config dataclasses from which TOML keys, defaults, and metadata
  descriptions are derived (any helper type grouping harness settings for
  internal calls is provisional).
- [`read_shape` and `_Walk`](../../../../src/wio/config/shape.py) walk decoded
  TOML against the derived schema, merge omitted built-in harnesses in
  alphabetical order, and record inherited leaf paths with `source = "default"`.
- [`log_settings.py`](../../../../src/wio/config/log_settings.py) and
  [`CHECKS`](../../../../src/wio/config/checks.py) validate harness definitions,
  preference order, event-log variable names, and per-harness overrides on
  `[bundle]` and `[stages.<name>]` (keeping or renaming the check module is
  provisional).
- [`wio.formats.delivery`](../../../../src/wio/formats/delivery.pyi) provides
  shared, side-effect-free harness detection, delivery-threshold resolution, and
  stage-override resolution for `wio.context`, `wio.next`, `wio.describe`, and
  `wio.init` (its exact harness-settings parameter or container shape is
  provisional).
- [`wio.describe.delivery`](../../../../src/wio/describe/delivery.pyi) reads
  delivery-relevant config fields best-effort from raw TOML without failing
  offline or on invalid config (its exact field grouping on `DescribeSettings`
  is provisional).
- [`InitCommand`](../../../../src/wio/init/command.pyi) resolves the active
  harness from built-in top-level harness defaults via
  `wio.formats.delivery.resolve_active_harness` when deciding whether to
  create `.claude/skills/` symlinks during `wio init`.
- [`identify`](../../../../src/wio/log/identify.py),
  [`LogSink`](../../../../src/wio/log/sink.py), and
  [`wio.cli.table`](../../../../src/wio/cli/table.py) wire top-level harness
  definitions, preference order, and `Log.record_env_vars` into event-log
  session identification.
- [`schema_references.py`](../../../../src/wio/describe/schema_references.py),
  [`registry.py`](../../../../src/wio/describe/registry.py), package `README.md`
  files, [`src/wio/GLOSSARY.md`](../../../../src/wio/GLOSSARY.md), and
  [`docs/concepts.md`](../../../../docs/concepts.md) carry the offline CLI
  reference and lasting engine documentation for harness configuration.

## Constraints

- **Component isolation (`tach`):** Promoting harness configuration and
  decoupling `wio.formats.delivery`, `wio.describe.delivery`, and `wio.init`
  from `Log` must preserve every dependency boundary declared in
  [`tach.toml`](../../../../tach.toml), verified at Work level by
  `uv run --no-sync tach check` across `src/` and `tests/`.
- **Offline, deterministic `wio describe`:** Best-effort config reading in
  [`wio.describe.delivery`](../../../../src/wio/describe/delivery.py) must
  remain offline, deterministic, and non-raising outside a git repository or
  when `.agents/wio/config.toml` is missing, unreadable, malformed, or invalid,
  verified at Work level by `wio describe` unit and acceptance tests.
- **No runtime regression on harness behavior:** Session identification,
  `$WIO_PREFER_HARNESS` precedence, delivery-threshold resolution, per-harness
  stage overrides, and `wio init` Claude-harness symlink detection must
  preserve existing observable behavior for equivalent top-level configuration,
  verified at Work level by `make check` and `make slow`.
- **Required vs. provisional design boundaries:** Top-level `Config.harnesses`,
  `Config.prefer_harness`, `Log.record_env_vars`, and removing `Log` from
  `wio.formats.delivery`, `wio.describe.delivery`, and `wio.init` are required;
  the exact Python wrapper or argument list used to pass `harnesses` and
  `prefer_harness` across internal boundaries and whether config checks stay in
  `log_settings.py` or move to a renamed module are provisional for
  `architecture`.

## Visuals

Checked against `main` at `be5e2fb`.

### Before (`main` at `be5e2fb`)

```mermaid
flowchart LR
    Log["Config.log ([log])<br/>harnesses, prefer_harness,<br/>record_env_vars"]
    CfgChecks["wio.config checks<br/>(bundle.harnesses,<br/>stages.&lt;name&gt;.harnesses)"]
    FmtDelivery["wio.formats.delivery<br/>(takes Log)"]
    DescDelivery["wio.describe.delivery<br/>(DescribeSettings.log)"]
    CtxNext["wio.context / wio.next"]
    Init["wio.init<br/>(InitCommand, default Log)"]
    LogId["wio.log<br/>(identify, LogSink)"]

    Log --> CfgChecks
    Log --> FmtDelivery
    Log --> CtxNext
    Log --> DescDelivery
    Log --> Init
    Log --> LogId
    CtxNext --> FmtDelivery
    DescDelivery --> FmtDelivery
    Init --> FmtDelivery
```

### After (proposed)

```mermaid
flowchart LR
    Harnesses["Config top-level (added)<br/>harnesses ([harnesses.&lt;name&gt;])<br/>prefer_harness"]
    Log["Config.log (changed)<br/>record_env_vars only<br/>(harnesses, prefer_harness removed)"]
    CfgChecks["wio.config checks (changed)<br/>validates against top-level harnesses"]
    FmtDelivery["wio.formats.delivery (changed)<br/>decoupled from Log"]
    DescDelivery["wio.describe.delivery (changed)<br/>reads top-level keys; no Log field"]
    CtxNext["wio.context / wio.next (changed)"]
    Init["wio.init (changed)<br/>InitCommand, decoupled from Log"]
    LogId["wio.log (changed)<br/>identify, LogSink"]

    Harnesses --> CfgChecks
    Harnesses --> FmtDelivery
    Harnesses --> CtxNext
    Harnesses --> DescDelivery
    Harnesses --> Init
    Harnesses --> LogId
    Log --> LogId
    CtxNext --> FmtDelivery
    DescDelivery --> FmtDelivery
    Init --> FmtDelivery
```

## Acceptance criteria

### **AC-1** Top-level `harnesses` and `prefer_harness` schema, defaults, and inspection

`Config` exposes top-level `harnesses` and `prefer_harness` while `Log` retains
only `record_env_vars`, and `wio config list` / `wio config show` surface those
key paths with accurate `file` and `default` sources.

Affected interfaces:

- `Config.harnesses: frozendict[str, Harness]` (default: built-ins
  `"antigravity"`, `"claude-code"`, and `"codex"` with their existing `session`
  and `parent` tuples), `Config.prefer_harness: tuple[str, ...] = ()`, and
  `Log.record_env_vars: tuple[str, ...] = ("AI_AGENT",)` (with no `harnesses` or
  `prefer_harness` attributes on `Log`) in
  [`src/wio/models/config.py`](../../../../src/wio/models/config.py).
- CLI: `wio config list [--json]` and `wio config show <key> [--json]`.

#### Empty config inherits built-in harnesses and defaults

- **Given** an empty `.agents/wio/config.toml`.
- **When** `wio config list` (and `wio config list --json`) or
  `wio config show <key>` runs.
- **Then** `harnesses.antigravity.{session,parent}`,
  `harnesses.claude-code.{session,parent}`, `harnesses.codex.{session,parent}`,
  `prefer_harness = []`, and `log.record_env_vars = ["AI_AGENT"]` appear with
  source `default`, and no `log.harnesses.*` or `log.prefer_harness` keys exist.

#### Configured harness replaces its built-in entry wholesale

- **Given** `.agents/wio/config.toml` setting top-level
  `prefer_harness = ["codex", "antigravity"]` and `[harnesses.codex]` with
  `session = ["MY_CODEX"]` and no `parent` key.
- **When** the config is loaded and inspected via `wio config list --json`.
- **Then** `harnesses.codex.session` is `["MY_CODEX"]` with source `file`,
  `harnesses.codex.parent` is `[]` with source `default` (not inherited from the
  built-in `codex` entry), omitted built-ins `antigravity` and `claude-code`
  keep their default `session` and `parent` values with source `default`, and
  `prefer_harness` is `["codex", "antigravity"]` with source `file`.

#### Custom harness merges alongside built-ins

- **Given** `.agents/wio/config.toml` defining `[harnesses.custom]` with
  `session = ["CUSTOM_SID"]` and `parent = ["CUSTOM_PID"]`.
- **When** the config is loaded.
- **Then** `Config.harnesses` contains `"custom"` alongside the three built-in
  harnesses, with `harnesses.custom.session` and `harnesses.custom.parent`
  tagged `file`.

### **AC-2** Reject removed `[log.harnesses]` and `[log] prefer_harness` keys

`wio config check` rejects removed `[log.harnesses]` and `[log] prefer_harness`
configuration as unknown keys in `[log]` while continuing to accept valid
`[log] record_env_vars`.

Affected interface: `wio config check [--json]` returning exit code `1` with
error `Diagnostic` records on invalid config and exit code `0` on valid config.

#### Legacy `[log.harnesses.<name>]` is rejected

- **Given** `.agents/wio/config.toml` defining `[log.harnesses.custom]` with
  `session = ["CUSTOM_SID"]`.
- **When** `wio config check` (and `--json`) runs.
- **Then** it exits `1` and emits an error diagnostic at `log.harnesses`
  reporting unknown key `harnesses` in `[log]` and naming the top level of the
  config.

#### Legacy `[log] prefer_harness` is rejected

- **Given** `.agents/wio/config.toml` setting `prefer_harness = ["codex"]` under
  `[log]`.
- **When** `wio config check` (and `--json`) runs.
- **Then** it exits `1` and emits an error diagnostic at `log.prefer_harness`
  reporting unknown key `prefer_harness` in `[log]` and naming the top level of
  the config.

#### Valid `[log] record_env_vars` remains accepted

- **Given** `.agents/wio/config.toml` setting `[log]` with
  `record_env_vars = ["AI_AGENT", "MY_VAR"]` and no removed `[log]` keys.
- **When** `wio config check` runs.
- **Then** it exits `0` and loads
  `Config.log.record_env_vars == ("AI_AGENT", "MY_VAR")`.

### **AC-3** Validation on top-level `harnesses`, `prefer_harness`, and overrides

`wio config check` validates top-level `harnesses` and `prefer_harness` at their
promoted key paths and checks `[bundle.harnesses.<name>]` and
`[stages.<name>.harnesses.<name>]` against the merged top-level `harnesses` map.

Affected interface: `wio config check [--json]` emitting `Diagnostic` records
with `where` paths under `harnesses.<name>`, `prefer_harness`,
`bundle.harnesses`, and `stages.<name>.harnesses`.

#### Invalid harness definitions report under `harnesses.<name>`

- **Given** `.agents/wio/config.toml` containing any of: `[harnesses.none]`, a
  non-bare-key harness name, missing or empty `session`, an invalid environment
  variable name in `session` or `parent`, or repeated variable names in
  `session` or `parent`.
- **When** `wio config check` runs.
- **Then** it exits `1` and emits error diagnostics at `harnesses.<name>`,
  `harnesses.<name>.session`, or `harnesses.<name>.parent` preserving the
  existing validation rules (including rejecting `"none"` as reserved by
  `WIO_PREFER_HARNESS`).

#### Invalid `prefer_harness` entries report at `prefer_harness`

- **Given** `.agents/wio/config.toml` with top-level `prefer_harness` naming an
  undeclared harness or repeating a harness name.
- **When** `wio config check` runs.
- **Then** it exits `1` and emits error diagnostics at `prefer_harness`.

#### Bundle and stage harness overrides validate against top-level `harnesses`

- **Given** `.agents/wio/config.toml` declaring `[harnesses.custom]` and
  referencing both `custom` and undeclared `ghost` under `[bundle.harnesses]`
  and `[stages.<name>.harnesses]`.
- **When** `wio config check` runs.
- **Then** `custom` is accepted while `ghost` produces error diagnostics at
  `bundle.harnesses` and `stages.<name>.harnesses`.

### **AC-4** Shared delivery and stage-resolution boundaries decouple from `Log`

`wio.formats.delivery` resolves the active harness, delivery thresholds, and
per-harness stage overrides from top-level harness configuration without
accepting or importing `Log`, and `wio.context`, `wio.next`, and `wio.init`
wire top-level `Config` harness settings or built-in defaults into it without
depending on `Log`.

Affected interfaces:

- `resolve_active_harness`, `resolve_stage_settings`, and
  `resolve_delivery_thresholds` in
  [`src/wio/formats/delivery.pyi`](../../../../src/wio/formats/delivery.pyi)
  accept top-level harness definitions and preference order (directly or via a
  provisional harness-settings container) with no `Log` parameter or import,
  returning `str | None`, `ResolvedStage`, and `DeliveryThresholds`.
- `InitCommand` in
  [`src/wio/init/command.pyi`](../../../../src/wio/init/command.pyi) calls
  `resolve_active_harness` with built-in top-level harness defaults and does
  not import `Log`.
- CLI consumers: `wio context`, `wio next [--json]`, and `wio init`.

#### Active harness, stage overrides, and delivery thresholds honor top-level config

- **Given** `.agents/wio/config.toml` with `[harnesses.custom]`
  (`session = ["CUSTOM_SID"]`), top-level
  `prefer_harness = ["custom", "codex"]`,
  `[bundle.harnesses.custom] size_threshold = 100`, and
  `[stages.<name>.harnesses.custom]` setting `session = "fresh"` and
  `next_metadata = "custom-meta"`, with both `CUSTOM_SID` and `CODEX_THREAD_ID`
  set in the environment.
- **When** `wio context` and `wio next --json` run.
- **Then** `custom` is selected as the active harness, `wio context` applies the
  `100`-byte delivery threshold, `wio next --json` emits `session = "fresh"`
  and `next_metadata = "custom-meta"`, and `wio context` emits `session: fresh`
  in its bundle header while continuing to omit `next_metadata`.

#### `WIO_PREFER_HARNESS` precedence and ambiguity fallback are preserved

- **Given** an environment matching two harnesses configured in top-level
  `harnesses` and a non-empty top-level `prefer_harness`.
- **When** `$WIO_PREFER_HARNESS` is set to a valid harness name, `"none"`, or
  only unknown harness names.
- **Then** a valid `$WIO_PREFER_HARNESS` overrides top-level `prefer_harness`;
  `"none"` clears preference so stage overrides fall back to stage defaults and
  delivery thresholds take the conservative minimum across matched harnesses;
  and unknown names are ignored silently without falling back to
  `prefer_harness`.

#### `wio init` detects built-in harnesses without `Log`

- **Given** a git repository with no `.agents/wio/config.toml` and
  `CLAUDE_CODE_SESSION_ID` set alongside `CODEX_THREAD_ID` with
  `WIO_PREFER_HARNESS="claude-code"`.
- **When** `wio init` runs without `--no-skills` or `--skills-symlink-claude`.
- **Then** `InitCommand` resolves `"claude-code"` via `resolve_active_harness`
  using built-in top-level harness defaults (without importing `Log`) and
  creates the relative `.claude/skills/<name>` symlinks.

### **AC-5** Best-effort `wio describe` reads promoted top-level keys without `Log`

`wio.describe.delivery` extracts top-level `[harnesses.<name>]` and
`prefer_harness` best-effort from `.agents/wio/config.toml` without depending on
`Log`, and ignores removed `[log]` harness keys.

Affected interface: `DescribeSettings` and
`read_describe_settings(repository: Repository, files: FileSystem) -> DescribeSettings`
in [`src/wio/describe/delivery.pyi`](../../../../src/wio/describe/delivery.pyi)
expose `bundle: Bundle` and best-effort harness definitions plus preference
order with no `log: Log` field or `Log` import.

#### Promoted top-level harness config drives `wio describe` auto-delivery

- **Given** `.agents/wio/config.toml` defining `[harnesses.custom]`
  (`session = ["CUSTOM_SID"]`), top-level
  `prefer_harness = ["custom", "codex"]`, and
  `[bundle.harnesses.custom] size_threshold = 100`, with both `CUSTOM_SID` and
  `CODEX_THREAD_ID` set.
- **When** `wio describe` runs.
- **Then** `wio describe` resolves `custom`'s `100`-byte threshold, writes
  oversized output to a temporary file, prints only its path to `stdout`, and
  writes the spill `note:` to `stderr`.

#### Legacy `[log.harnesses]` and `[log] prefer_harness` are ignored best-effort

- **Given** `.agents/wio/config.toml` containing only `[log.harnesses.custom]`
  (`session = ["CUSTOM_SID"]`) and `[log] prefer_harness = ["custom"]`, with
  `CUSTOM_SID` set.
- **When** `read_describe_settings` and `wio describe` run.
- **Then** the removed `[log]` keys are ignored without raising, built-in
  harnesses and empty `prefer_harness` apply, and `CUSTOM_SID` does not trigger
  harness detection.

#### Offline and malformed config fallbacks remain intact

- **Given** a working directory outside any git repository, a missing
  `.agents/wio/config.toml`, malformed TOML, or invalid types for top-level
  `harnesses` or `prefer_harness`.
- **When** `read_describe_settings` and `wio describe` run.
- **Then** invalid or absent fields fall back per field to the built-in
  harnesses and empty `prefer_harness` without raising or failing the command.

### **AC-6** Event-log identification uses top-level harnesses and `log` env vars

`wio.log` identifies active harness sessions from top-level `harnesses` and
`prefer_harness` while continuing to record extra variables from
`log.record_env_vars` and all `WIO_*` environment variables.

Affected interfaces: `identify` in
[`src/wio/log/identify.py`](../../../../src/wio/log/identify.py) (accepting
top-level `harnesses: Mapping[str, Harness]` and
`prefer_harness: tuple[str, ...]` directly or via the provisional
harness-settings container alongside `log: Log`, `environment: Environment`, and
`stdio: Stdio`, and returning `SessionIdentity`), `LogSink` in
[`src/wio/log/sink.py`](../../../../src/wio/log/sink.py), and logged CLI
commands (`wio context`, `wio trailers --result`, `wio log review`).

#### Custom top-level harness and `prefer_harness` populate event envelopes

- **Given** `.agents/wio/config.toml` with `[harnesses.custom]`
  (`session = ["CUSTOM_SID"]`, `parent = ["CUSTOM_PID"]`), top-level
  `prefer_harness = ["custom", "codex"]`, and
  `[log] record_env_vars = ["EXTRA_ID"]`, with `CUSTOM_SID`, `CUSTOM_PID`
  (distinct from `CUSTOM_SID`), `CODEX_THREAD_ID`, `EXTRA_ID`, and `WIO_AUTO=1`
  set in the environment.
- **When** a logged command records an event.
- **Then** the JSONL event envelope records `harness = "custom"`, `session` from
  `CUSTOM_SID`, `parent` from `CUSTOM_PID`, `matches` listing matched harnesses
  in config order, and `ids` containing the harness variables, `EXTRA_ID`, and
  `WIO_AUTO`.

#### Unknown `WIO_PREFER_HARNESS` entry still warns on `stderr`

- **Given** two matching harnesses from top-level `harnesses` and
  `WIO_PREFER_HARNESS="unknown,codex"`.
- **When** `identify` or a logged command runs.
- **Then** `stderr` receives
  `warning: WIO_PREFER_HARNESS names unknown harness 'unknown'` and `codex` is
  selected.

### **AC-7** `wio describe` and repository docs reflect top-level harness keys

`wio describe` (text and `--json`) and repository documentation document
top-level `[harnesses.<name>]`, `prefer_harness`, and the narrowed `[log]`
table with no stale `log.harnesses` or `log.prefer_harness` references.

Affected interfaces: `wio describe [config|context|next|describe|log] [--json]`,
[`src/wio/config/README.md`](../../../../src/wio/config/README.md),
[`src/wio/formats/README.md`](../../../../src/wio/formats/README.md),
[`src/wio/describe/README.md`](../../../../src/wio/describe/README.md),
[`src/wio/init/README.md`](../../../../src/wio/init/README.md),
[`src/wio/log/README.md`](../../../../src/wio/log/README.md),
[`src/wio/GLOSSARY.md`](../../../../src/wio/GLOSSARY.md), and
[`docs/concepts.md`](../../../../docs/concepts.md).

#### `wio describe` reports top-level `harnesses` and `prefer_harness`

- **Given** the delivered codebase.
- **When** `wio describe` runs for the engine overview and `config`, `context`,
  `next`, `describe`, and `log` in both text and `--json`.
- **Then** the output documents top-level `harnesses.<name>`, `prefer_harness`,
  `"built-in harnesses"`, and `log.record_env_vars`, and contains no references
  to `log.harnesses` or `log.prefer_harness`.

#### Repository documentation matches the promoted config layout

- **Given** the delivered repository documentation.
- **When** inspecting [`docs/concepts.md`](../../../../docs/concepts.md),
  [`src/wio/GLOSSARY.md`](../../../../src/wio/GLOSSARY.md), and the affected
  package `README.md` files (including `src/wio/init/README.md`).
- **Then** every config index entry, glossary pointer, table description, and
  narrative reference points to top-level `[harnesses.<name>]` and
  `prefer_harness` (or built-in top-level harness defaults), and `[log]`
  documents only event-log settings.

## Additional context

- [`src/wio/models/config.py`](../../../../src/wio/models/config.py) is the
  single source of truth for TOML config keys via
  [`src/wio/config/schema.py`](../../../../src/wio/config/schema.py), so placing
  `harnesses` and `prefer_harness` directly on `Config` drives schema
  validation, `unknown_key` table suggestions, and `wio config list` / `show`
  automatically.
- `.agents/wio/config.toml` in this repository currently declares no `[log]`
  table and relies on built-in harnesses, so it requires no schema migration for
  this Work.
