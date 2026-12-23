# `wio.lock`

`wio.lock` implements the workflow lockfile component (`wio lock` and
`wio lock check`): deterministic snapshotting of workflow inputs
([snapshot.py](snapshot.py)), version-1 TOML serialization and parsing
([codec.py](codec.py)), snapshot diffing ([diff.py](diff.py)), `lock_id`
computation ([api.py](api.py)), and the CLI command handler
([command.py](command.py)).

## Guarantees

- **Deterministic version-1 snapshot.** `build_snapshot` and `serialize` (typed
  in [api.pyi](api.pyi)) snapshot `.agents/wio/config.toml`, all templates
  sorted by `name`, all rules across `.agents/wio/rules/` sorted by
  `(ruleset, code)`, and all stage-referenced project skills (excluding
  user-level skills) via [ports.pyi](ports.pyi) sorted by `name`, using
  repo-relative POSIX paths and LF line endings so unchanged inputs produce
  byte-identical output (verified by
  [test_lock.py](../../../tests/unit/lock/test_lock.py) and
  [test_system.py](../../../tests/acceptance/lock/test_system.py)).
- **Drift detection and config gating.** `wio lock` validates config before
  writing `.agents/wio/wio.lock` (never writing on invalid config);
  `wio lock check [--json]` renders `check_lockfile_diagnostics(...,
  missing_is_error=True)` through `wio.formats.render_check` on `stdout`
  (empty `stderr`), emitting `The lockfile passes.` (or `[]`) with exit `0`
  when synced and exit `1` with error diagnostics when drifted, missing,
  unreadable, or malformed.
- **Shared `Diagnostic` builder.** `check_lockfile_diagnostics` (typed in
  [api.pyi](api.pyi)) translates missing (when `missing_is_error=True`),
  unreadable/malformed, and drifted lockfiles into `Diagnostic` records on
  `.agents/wio/wio.lock`. Consolidated `wio check` passes the default
  `missing_is_error=False`, returning `()` when `.agents/wio/wio.lock` is
  absent so repositories without a lockfile still pass `wio check` (covered by
  [test_diagnostics.py](../../../tests/unit/lock/test_diagnostics.py)).
- **Stable `lock_id`.** `lock_id(text)` returns the first 12 lower-case hex
  digits of the SHA-256 of the UTF-8 serialized lockfile text.
- **Architecture boundary.** `wio.lock` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by `tach.toml`, imports no sibling components, and accesses files only
  through `wio.io.ports.FileSystem`.
