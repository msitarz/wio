# `wio.next`

`wio.next` implements the Next step advisor (`wio next [<work>] [--json]`):
chronological `Wio-*` history reading with revert dropping
([history.py](history.py)), git-ref landing verification
([completion.py](completion.py)), retired-Work delivery verification
([retired.py](retired.py)), Work state, gate-pass, staleness, and
readiness evaluation ([state.py](state.py)), deterministic text and JSON
rendering ([render.py](render.py)), and the CLI command handler
([command.py](command.py)).

## Guarantees

- **Chronological effective records.** `read_effective_records`
  ([`history.pyi`](history.pyi)) walks first-parent commits via
  `wio.io.ports.History`, parses `Wio-*` trailers (including optional
  `Wio-Pipeline` onto `EffectiveRecord.pipeline`) with
  `wio.formats.records.read` using the configured `trailers.reader` (`scan` or
  `git`), preserves in-commit record order, skips commits without records,
  malformed records (including malformed `Wio-Pipeline`), and `Wio-Work: none`,
  and returns immutable `EffectiveRecord` values oldest-to-newest (verified by
  [test_history.py](../../../tests/unit/next/test_history.py)).
- **Revert dropping and restoration.** Standard git revert lines
  (`This reverts commit <sha>.`, matching full or unique prefix SHAs) drop the
  reverted commit's records while keeping any `Wio-*` records on the revert
  commit itself; reverts naming a SHA absent from the walked history are
  ignored, and a revert of a revert restores the original commit's records.
- **State, gate-pass, staleness, and blocking evaluation.** `evaluate_next`
  skips unstarted `on_demand` actions (continuing started ones until passed),
  orders remaining actions by `after` (ties by name), advances through stages
  and passed gates (requiring `Wio-Judge: human` when `stage.judge == "human"`,
  and redoing the previous stage or retrying a first-stage gate on `fail` or
  `unknown`), resets actions invalidated by direct, `@descendants:<action>`, or
  `@dependencies:<action>` records, attaches resolved stage metadata (`gate`,
  `session`, `judge`, `next_metadata`), and marks Works `blocked` with sorted
  `blocked_by` ids when the proposed action's `after` lists
  `@dependencies:<action>` or `@descendants:<action>` (parsed via
  [`after_ref.pyi`](../formats/after_ref.pyi)) whose target action is not yet
  complete on a dependency or descendant Work, without hardcoding action names
  (verified by [test_state.py](../../../tests/unit/next/test_state.py) and
  [test_scoped_after.py](../../../tests/unit/next/test_scoped_after.py)).
- **Harness-aware stage resolution.** [`evaluate_next`](state.py) resolves
  ready-stage `session` and `next_metadata` through
  [`resolve_stage_settings`](../formats/delivery.pyi) using the injected
  environment lookup ([`NextCommand`](command.py) passes `Environment.get`, and
  `evaluate_next` falls back to stage top-level defaults when `getenv` is
  omitted), so `wio next` and `wio context` share identical harness precedence
  without importing each other or `wio.log`. Unset override fields inherit stage
  defaults, `next_metadata = ""` clears to `None`, and `next_metadata` is
  omitted from text, JSON, and `done` steps without emitting a `"harness"` key
  (verified by
  [stage override acceptance tests](../../../tests/acceptance/next/test_stage_overrides.py),
  [state unit tests](../../../tests/unit/next/test_state.py), and
  [render unit tests](../../../tests/unit/next/test_render.py)).
- **Human-gate bypass under `WIO_AUTO`.** [`NextCommand`](command.py) validates
  `WIO_AUTO` through [`auto_mode`](../env/auto.py) on every run (failing loudly
  on invalid values even before a human gate is reached) and passes `auto` to
  [`evaluate_next`](state.py); when `auto=True`, unconfirmed or agent-passed
  `judge = "human"` gates are bypassed without writing git commits or event logs
  and count the action complete for `@dependencies:<action>` and
  `@descendants:<action>`, so unsetting `WIO_AUTO` resurfaces the unconfirmed
  gate without falsifying the audit trail, while explicit non-`pass` records
  (`fail` or `unknown`) and agent-judged gates remain enforced (verified by
  [test_auto.py](../../../tests/unit/next/test_auto.py)).
- **Action guidance.** An action's optional `prolog` and `epilog` settings
  accept TOML strings, including multiline instructions. Both forms of
  `wio next` show the ready action's prolog before the context command. The
  latest effective, non-stale record in a current pipeline selects the action
  whose completed run can offer an available epilog. Starting a successor
  supersedes that handoff, and failures, reverts, and invalidation affect it
  through the same pipeline rules as readiness. A ready stage also previews its
  action's epilog if recording success would complete the action, including when
  automatic mode bypasses a later human gate. The available handoff comes first
  when both apply. In JSON, the optional `prolog` string and `epilogs` array are
  omitted when absent. Each epilog has `action` and `instruction` strings and an
  `available` boolean. Guidance changes the advice alone. Pipelines and
  records still govern stage selection, status, and gate results. Epilogs
  may repeat on successive reads because the advisor uses the Work's state,
  so write handoff instructions that are safe to repeat. See
  [the guidance scenarios](../../../tests/acceptance/next/test_action_guidance.py).
- **Completion refs.** `[actions.<name>].completion_ref` accepts an exact fully
  qualified git ref under `refs/` (validated by
  [`is_valid_completion_ref`](../formats/git_ref.py)).
  [`RevisionSnapshots`](completion.py) resolves each ref locally at most once
  per invocation and caches its first-parent effective records;
  [`evaluate_action_completion`](completion.py) compares the consumed
  `(commit, position)` evidence at `HEAD` and at the ref under the same
  pipeline, gate-mode, revert, and invalidation rules, returning the first
  matching outcome of `local_incomplete`, `no_stage_records`, `ref_unavailable`,
  `awaiting_ref`, or `landed` (short-circuiting before reading the ref for the
  first two). Unlanded prerequisites on `after` targets (plain,
  `@dependencies:<action>`, `@descendants:<action>`, including on-demand actions
  with a `completion_ref`) or terminal completed actions mark the Work `blocked`
  with sorted `completion_blockers` in JSON (omitted when empty) and actionable
  advice in text, withhold `command` and `prolog`, and coexist with any
  available `epilog` (verified by
  [test_completion.py](../../../tests/unit/next/test_completion.py),
  [test_guide_dependent_actions.py](../../../tests/unit/next/test_guide_dependent_actions.py),
  and
  [test_action_completion_refs.py](../../../tests/acceptance/next/test_action_completion_refs.py)).
- **CLI, rendering, and offline discovery.** `wio next` lists all ready Works,
  active Works blocked on a completion ref, and active Works with an available
  epilog, including blocked and done Works.
  Ready Works carry stage metadata, `wio context <work> <action> <stage>`, and
  follow-up guidance. The command reports when nothing is ready or available.
  `wio next <work>` inspects one Work's ready, blocked, or done state and exits
  2 on an unknown Work; `--json` emits single-line JSON via
  `wio.formats.encode_json`; `wio.cli.table` loads `NextCommand` lazily and
  `wio.describe.registry` keeps `next` synchronized (verified by
  [test_render.py](../../../tests/unit/next/test_render.py),
  [test_command.py](../../../tests/unit/next/test_command.py),
  [test_next.py](../../../tests/acceptance/next/test_next.py), and
  [test_system.py](../../../tests/acceptance/next/test_system.py)).
- **Retired-Work delivery verification.** [`RetiredDeliveryChecker`](retired.py)
  ([`retired.pyi`](retired.pyi)) satisfies
  `wio.contracts.ports.RetiredDeliveryChecker` structurally using
  [`RevisionSnapshots`](completion.py), [`evaluate_action_evidence`](state.py),
  and [`evaluate_action_completion`](completion.py) so `wio contracts check`
  reuses `wio.next` semantics without cross-component imports. It resolves the
  exact pipeline solely from `EffectiveRecord.pipeline` on the latest fresh
  effective record for `(work_id, action)` (with no candidate-template fallback,
  returning `Unsatisfied` when missing or naming a stage absent from
  `config.stages`), reads `HEAD` and each distinct `completion_ref` at most once
  per instance with zero `History.list_files` or `History.show` calls, and
  bypasses unconfirmed or agent-passed `judge = "human"` gates regardless of
  `WIO_AUTO`. `wio next` itself stays active-only for `depends_on` and ignores
  absent or retired ids without invoking `RetiredDeliveryChecker` (verified by
  [test_retired.py](../../../tests/unit/next/test_retired.py)).
- **Read-only and deterministic.** `wio.next` never writes to the working tree,
  git repository, or event log, and produces byte-for-byte identical output for
  identical inputs with no timestamps.
- **Architecture boundary.** `wio.next` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by `tach.toml` and imports no sibling components or `wio.cli`.
