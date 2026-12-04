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
  `wio lock check` exits `0` when up to date and non-zero with each added,
  removed, or changed entry (or error) when drifted, missing, or malformed.
- **Stable `lock_id`.** `lock_id(text)` returns the first 12 lower-case hex
  digits of the SHA-256 of the UTF-8 serialized lockfile text.
- **Architecture boundary.** `wio.lock` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by `tach.toml`, imports no sibling components, and accesses files only
  through `wio.io.ports.FileSystem`.
