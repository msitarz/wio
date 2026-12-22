# `wio.context`

The component behind `wio context <work> <action> <stage>`. It compiles a
deterministic context bundle for an agent session and records a `context`
event.

## Refusing what cannot be trusted

Input validation runs in a fixed order ([`inputs.py`](inputs.py),
[`known_work.py`](known_work.py)):

1. Settings must pass config validation.
2. The requested Work must exist and be readable (same refusal reasons as
   [`wio contracts show`](../contracts/README.md#showing-a-work)).
3. The requested action and stage must be declared in config.

Non-fatal issues emit warnings without blocking delivery: a stage outside the
Work's pipeline ([`pipeline.py`](pipeline.py)), empty Work roots
([`no_roots.py`](no_roots.py)), an inline bundle body exceeding the
[configured threshold](../GLOSSARY.md) ([`size_warning.py`](size_warning.py)),
`--output <path>` inside the worktree ([`delivery.py`](delivery.py)), or a
drifted/malformed `.agents/wio/wio.lock` checked through
[`LockChecker`](ports.pyi) (covered by
[test_lock_integration.py](../../../tests/unit/context/test_lock_integration.py)).

## Bundle composition

[`compiler.py`](compiler.py), [`composition.py`](composition.py), and
[`assembly.py`](assembly.py) build the bundle from five parts in order:
metadata/header (with SHA-256 [`bundle_id`](identity.py) over header and body),
stage guidance (goal, skill `SKILL.md` pointer via
[`wio.config`](../config/README.md#finding-a-skill), or pure `judge = "human"`
gate guidance), resolved contract without
metadata or directive comments, grouped and sorted rules, and the fixed
compaction-reminder closing line. [`Composition`](composition.py) validates
`WIO_AUTO` via [`auto_mode`](../env/auto.py) on every valid request (failing
loudly on typos regardless of stage judge) and passes `auto` to
[`stage_guidance`](guidance.py), so pure human gates note active `WIO_AUTO`
bypass instead of asking for `--judge human` while non-human stages stay
unchanged (covered by
[auto context tests](../../../tests/unit/context/test_auto.py)).
[`Composition`](composition.py) also resolves the active harness's effective
`session` via [`resolve_stage_settings`](../formats/delivery.pyi) using
[`Environment.get`](../env/ports.pyi) (falling back to `stage.session` when
`environment` is unset or no single harness resolves) before calling
[`heading.header`](heading.py), emitting `session: any` or `session: fresh` and
never including `next_metadata` in worker bundles (covered by
[stage session acceptance tests](../../../tests/acceptance/context/test_stage_session.py)
and [composition unit tests](../../../tests/unit/context/test_composition.py)).

## Output delivery

[`ContextSpec`](__init__.py) and [`ContextCommand`](command.py) delegate CLI
delivery flags (`--output [<path>] | --inline`, with no `--json`) and target
resolution to the
[shared delivery policy](../formats/README.md#shared-delivery-policy) so
`wio context` and `wio describe` honor identical harness detection and
per-harness thresholds.

- **Automatic harness file delivery.** In an active harness session without
  `--output` or `--inline`, when full rendered UTF-8 output (`bundle.text`)
  exceeds the [effective threshold](../GLOSSARY.md),
  [`delivery.py`](delivery.py) writes `$TMPDIR/wio/<repo_key>/<bundle.id>.md`,
  prints only its path so harnesses do not truncate long bundles, and emits a
  one-line `note:` on `stderr` via [`spill_note`](../formats/delivery.pyi) only
  after the automatic write succeeds (reporting byte count, path, and
  `--inline`). Bare `--output`, explicit `--output <path>`, human callers,
  harness runs at or below the effective threshold, `--inline`, and failed
  writes emit no spill note. Human callers, harness runs at or below the
  effective threshold, and `--inline` write `bundle.text` directly to `stdout`
  without creating a temporary file. Environments whose `$TMPDIR` or system temp
  directory is unwritable require `--output <path>` or `--inline`; file and
  temp-directory errors fail closed with exit 2, empty `stdout`, and no recorded
  `context` event.
- **Inline-only body-size warnings.** File delivery already protects against
  inline `stdout` truncation, so [`size_warning.py`](size_warning.py) runs only
  on inline delivery and compares `bundle.size` (body bytes) against the
  [configured threshold](../GLOSSARY.md); unconfigured runs relying on the
  `4096`-byte auto-delivery fallback emit no warning.
- **Warning and event ordering.** Compiler and lockfile warnings emit before
  delivery so a write failure cannot hide them. For gate stages,
  [`gate_start.py`](gate_start.py) reads the starting commit and dirty flag
  before delivery so an in-worktree bundle does not affect the dirty check;
  inside-worktree warnings, any automatic-spill `note:`, and gate-read warnings
  emit in order only after delivery succeeds (and are omitted if delivery
  fails), followed by recording one
  `context` event (with gate start/dirty and the 12-char `lock_id` when a valid
  `.agents/wio/wio.lock` is present) through [`entry.py`](entry.py). Covered by
  [auto-delivery acceptance tests](../../../tests/acceptance/context/test_auto_delivery.py),
  [delivery acceptance tests](../../../tests/acceptance/context/test_delivery.py),
  and [command unit tests](../../../tests/unit/context/test_command.py).

## Modules

- Command & delivery: [`command.py`](command.py), [`delivery.py`](delivery.py),
  [`size_warning.py`](size_warning.py), [`entry.py`](entry.py),
  [`gate_start.py`](gate_start.py).
- Validation & composition: [`inputs.py`](inputs.py),
  [`known_work.py`](known_work.py), [`pipeline.py`](pipeline.py),
  [`no_roots.py`](no_roots.py), [`compiler.py`](compiler.py),
  [`composition.py`](composition.py), [`assembly.py`](assembly.py),
  [`identity.py`](identity.py), [`heading.py`](heading.py),
  [`guidance.py`](guidance.py), [`section.py`](section.py),
  [`roots.py`](roots.py), [`grouping.py`](grouping.py),
  [`ordering.py`](ordering.py), [`rendering.py`](rendering.py).
- Ports & tests: [`ports.pyi`](ports.pyi),
  [unit tests](../../../tests/unit/context/).
