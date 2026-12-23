# `wio.config`

The component behind `wio config` (`list`, `show`, `check`) and the
`Settings` loader consumed by every other command. Local terms are in
[GLOSSARY.md](GLOSSARY.md).

## Package invariants

- **One validated `Config`.** [`loader.py`](loader.py) reads
  `.agents/wio/config.toml`, applies defaults, and runs [`checks.py`](checks.py)
  so every command either receives a valid `Config` or exits with a `WioError`.
- **Unknown keys are errors.** [`shape.py`](shape.py) rejects any key the
  schema does not declare, catching typos at `wio config check`.
- **Pure human approval gates.** [`shape.py`](shape.py) enforces that stages
  with `judge = "human"` set neither `goal`, `skill`, nor `session = "fresh"`
  at stage level or inside `[stages.<name>.harnesses.<harness>]` (verified by
  [test_human_gate.py](../../../tests/unit/config/test_human_gate.py) and
  [test_shape.py](../../../tests/unit/config/test_shape.py));
  [`guidance.py`](../context/guidance.py) renders confirmation guidance without
  requiring `goal` or `skill`, and `.agents/wio/config.toml` pairs each
  fresh-session agent review gate with a pure human confirmation gate.
- **Scoped `after` references.** [`pipelines.py`](pipelines.py) validates
  `[actions.<name>].after` via [`after_ref.pyi`](../formats/after_ref.pyi),
  accepting declared same-Work action names as well as `@dependencies:<action>`
  and `@descendants:<action>` targeting declared actions while rejecting
  unknown `@` prefixes, empty targets, undeclared actions, and same-Work cycles
  (verified by
  [test_after_scoped.py](../../../tests/unit/config/test_after_scoped.py)).
- **Config-only checks.** Checks that need rule files or template files belong
  to `wio rules check` and `wio templates check`, not here.

## Harnesses

[`log_settings.py`](log_settings.py) validates top-level `[harnesses.<name>]`
definitions (the `session`, optional `parent`, and optional `root` environment
variables by which [session identification](../log/README.md#harness-session)
recognizes a harness and records its immediate caller separately from its
top-level conversation) and top-level `prefer_harness` order, rejecting invalid
or duplicate variable names in `parent` and `root` alike. [`shape.py`](shape.py)
merges the built-in defaults from [`DEFAULT_HARNESSES`](../models/config.py)
(which maps Antigravity's root conversation to `root` rather than `parent`,
Codex's session variable to `parent`, and Claude Code to neither) in
alphabetical order, records `"default"` source entries for inherited `session`,
`parent`, and `root` fields, and lets an explicit `[harnesses.<name>]` table
replace its built-in entry as a whole (covered by
[log settings tests](../../../tests/acceptance/config/test_log_settings.py) and
[Antigravity acceptance tests](../../../tests/acceptance/log/test_antigravity.py)).
`check_bundle_harnesses` in [`log_settings.py`](log_settings.py) validates every
key in `[bundle.harnesses.<name>]` against that merged `Config.harnesses` table
so per-harness threshold overrides in [`Bundle.harnesses`](../models/config.py)
cannot silently target an unknown harness (covered by
[bundle harness acceptance tests](../../../tests/acceptance/config/test_bundle_harnesses.py)).
`check_stage_harnesses` in [`log_settings.py`](log_settings.py) validates every
key in `[stages.<name>.harnesses.<harness>]` against that same table so
per-harness overrides in [`Stage.harnesses`](../models/config.py) cannot
silently target an unknown harness (covered by
[stage harness acceptance tests](../../../tests/acceptance/config/test_stage_harnesses.py)).

## Log settings

[`log_settings.py`](log_settings.py) validates `[log]` event-log settings
(`record_env_vars` in [`Log`](../models/config.py)).

## Finding a skill

[`skills.py`](skills.py) resolves a stage's skill directory across configured
`[skills] paths`, `.agents/skills`, and `.claude/skills` (never the user's
home), shared by `wio config check` and `wio context`.

## Modules

- Loading & schema: [`loader.py`](loader.py), [`settings.py`](settings.py),
  [`schema.py`](schema.py), [`shape.py`](shape.py), [`keypath.py`](keypath.py).
- Checks: [`checks.py`](checks.py), [`pipelines.py`](pipelines.py),
  [`paths.py`](paths.py), [`selection.py`](selection.py),
  [`log_settings.py`](log_settings.py), [`skills.py`](skills.py),
  [`messages.py`](messages.py).
- Command & tests: [`command.py`](command.py), [`listing.py`](listing.py),
  [`report.py`](report.py), [unit tests](../../../tests/unit/config/).
