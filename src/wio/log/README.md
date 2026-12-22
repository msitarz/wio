# `wio.log`

The component behind `wio log` (`show`, `review`) and the append-only event
sink used by `wio context` and `wio trailers --result`.

## Where the log is

Events live in JSON-lines files under the Wio home (`$WIO_HOME` or
`~/.agents/wio`), keyed by repository so worktrees of one clone share a log.
See [`wio.env`](../env/README.md) for home-directory resolution.

## Harness session

[`identify.py`](identify.py) identifies the active harness and session id from
the environment variables configured in top-level
[harnesses](../config/README.md#harnesses) (with extra recorded variables from
[log settings](../config/README.md#log-settings)), falling back to time window
and working directory when unavailable. Built-in
[`DEFAULT_HARNESSES`](../models/config.py) detection covers `antigravity`
alongside `claude-code` and `codex`, resolving conversation and
root-conversation ids from plain environment variables while ignoring
per-tool-call metadata payloads and recording `parent` only when it differs from
`session` (verified by
[Antigravity unit tests](../../../tests/unit/log/test_antigravity.py) and
[Antigravity acceptance tests](../../../tests/acceptance/log/test_antigravity.py)).
It also merges every set `WIO_*`
variable via `Environment.with_prefix("WIO_")` in sorted key order after
configured harness and `log.record_env_vars` entries without duplicating keys
already present, because `WIO_*` variables carry control state (such as
`WIO_AUTO`) rather than secrets and must not be dropped by project config
overrides (verified by
[WIO_* identity tests](../../../tests/unit/log/test_wio_env_ids.py));
`WIO_LOG="off"` in [`sink.py`](sink.py) still short-circuits before calling
`identify`.

## Appending an event

[`sink.py`](sink.py) writes one JSON line per event in a single append using
the [versioned line codec](../formats/README.md#event-log-lines). A write
failure never blocks the calling command: it emits a warning naming the path
(and advises configuring a harness write exception for `~/.agents/wio`).

## Showing recorded events

[`show.py`](show.py) reads the repository's event log and reports when each
stage of a Work was last entered and its recorded reviews.

## Recording a gate review without commit records

[`review.py`](review.py) implements `wio log review` for workflows that record
gate results only in the event log rather than in commit trailers.

## Modules

- Entry, ports & tests: [`command.py`](command.py), [`ports.pyi`](ports.pyi),
  [unit tests](../../../tests/unit/log/).
