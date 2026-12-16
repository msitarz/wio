# `wio.check`

`wio.check` implements the consolidated validation command (`wio check`): lazy
CLI specification ([`__init__.py`](__init__.py)), topic selection and command
execution ([`command.py`](command.py), typed in [`command.pyi`](command.pyi)),
and consumer-owned checker ports ([`ports.pyi`](ports.pyi)). The term
[Check topic](../../../GLOSSARY.md) is defined in the repository glossary.

## Guarantees

- **Single configuration load.** `CheckCommand` calls `ConfigLoader.load` at
  most once per invocation and passes the resulting `Config` to each active
  downstream checker ([`ports.pyi`](ports.pyi), [`command.pyi`](command.pyi)).
  Selecting any downstream topic still loads and validates
  `.agents/wio/config.toml` once so `Config` is available; selecting only
  `config` skips all downstream checkers.
- **Topic selection and aggregation.** [`select_topics`](command.pyi) resolves
  empty arguments to all five topics and deduplicates explicit topics in
  canonical order, while [`CheckSpec`](__init__.py) rejects unknown topics at
  argument parse time (exit `2`, usage on `stderr`). Invalid config content
  short-circuits downstream checks (exit `1`, diagnostics on `stdout`, empty
  `stderr`), while a missing repository or unreadable config propagates
  `ConfigurationError` (exit `2`). When config is valid, downstream errors do
  not short-circuit remaining selected topics, and absent `.agents/wio/wio.lock`
  produces no error ([`wio.lock`](../lock/README.md)).
- **Offline, deterministic output.** `wio.check` performs no network calls or
  event-log writes and formats all collected diagnostics via
  `wio.formats.render_check` (`sort_diagnostics` order; `"All checks pass.\n"`
  or `"[]\n"` when empty).
- **Import-light CLI startup.** [`__init__.py`](__init__.py) uses `lazy` imports
  so describing and configuring `wio check` loads no submodule under
  `wio.check`, following
  [import-light packaging](../cli/README.md#import-light-packages) and checked
  by
  [the CLI table integration tests](../../../tests/integration/cli/test_table.py).
- **Architecture boundary.** `wio.check` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by [`tach.toml`](../../../tach.toml), imports no sibling validation
  components, and communicates with them solely through [`ports.pyi`](ports.pyi)
  wired in [the CLI command table](../cli/table.py).

## Tests

Behaviour and wiring are covered by the
[unit tests](../../../tests/unit/check/test_check.py), the
[CLI wiring integration tests](../../../tests/integration/cli/test_check_wiring.py),
and the [acceptance tests](../../../tests/acceptance/check/test_check.py).
