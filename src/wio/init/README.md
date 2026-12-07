# `wio.init`

`wio.init` implements minimal project initialization (`wio init`): deterministic
starter config generation ([template.py](template.py), typed in
[template.pyi](template.pyi)), the non-destructive command handler
([command.py](command.py)), and the flagless CLI spec
([`__init__.py`](__init__.py)).

## Guarantees

- **Deterministic starter config.** `minimal_config` returns UTF-8 TOML with LF
  line endings, a single trailing newline, and no timestamps, declaring
  `deliver` (`implement`, `review` with `gate = true` and `session = "fresh"`)
  bound through `[works.defaults.actions]` so template-less Works can be created
  and advanced immediately while passing `wio config check` with zero
  diagnostics (covered by [unit tests](../../../tests/unit/init/test_init.py)
  and [acceptance tests](../../../tests/acceptance/init/test_init.py)).
- **Non-destructive preconditions.** `InitCommand` checks both
  `FileSystem.exists` and `FileSystem.is_symlink` so an existing regular file,
  directory, valid symlink, or broken symlink at `.agents/wio/config.toml` is
  refused with `WioError` (exit `2`, empty stdout, path untouched); running
  outside a git repository turns `Repository.root()`'s `RuntimeError` into
  `WioError` (exit `2`, empty stdout, no `.agents/wio/` directory created).
- **Minimal CLI surface.** `InitSpec` registers no options or subcommands,
  rejecting unsupported flags (`--migrate`, `--force`, `--json`) with exit `2`;
  `wio.cli.table` loads `InitCommand` lazily and `wio.describe.registry` keeps
  `init` synchronized offline.
- **Architecture boundary.** `wio.init` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by `tach.toml`, imports no sibling components, and reaches the repository and
  filesystem solely through `wio.io.ports`.
