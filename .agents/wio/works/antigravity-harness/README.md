<!-- wio
id = "gekc3y"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Antigravity harness support

## Purpose

`wio` recognizes Antigravity CLI (`agy`) sessions as a built-in harness, so
its event log records the session and its root conversation like it does for
Claude Code and Codex.

## Goals

- A built-in `antigravity` harness identifies the current `agy` conversation
  and can be overridden or preferred in config.
- A subagent conversation is linked to its root conversation in the log, which
  is the parent for a first-level subagent.

## Glossary

See [the source glossary](../../../../src/wio/GLOSSARY.md) for the shared
definitions of `Harness`, `Harness session`, `Environment`, and `Envelope` that
this Work builds on.

- **Conversation**: one `agy` `Harness session`, identified by a UUID.
- **Root conversation**: the top-level `agy` conversation that a subagent
  descends from.

## Non-Goals

- Choosing between inline and file output of `wio describe`, which consumes
  harness detection without changing it.
- Reading or recording `ANTIGRAVITY_SOURCE_METADATA`, whose `stepIndex` and
  `tool` fields change on every tool call.

## Assumptions

- **A-1**: `ANTIGRAVITY_CONVERSATION_ID` holds the current conversation's id in
  every `agy` session, subagents included.
- **A-2**: `ANTIGRAVITY_ROOT_CONVERSATION_ID` holds the top-level
  conversation's id in every `agy` session, matching
  `ANTIGRAVITY_CONVERSATION_ID` in a top-level conversation and differing in a
  first-level subagent (whether a nested subagent gets its direct parent or
  the top-level conversation is not confirmed).

## Mechanisms

- `Log.harnesses` (`frozendict[str, Harness]`) gains `"antigravity"` in
  alphabetical order (`antigravity`, `claude-code`, `codex`), defined as
  `Harness(session=("ANTIGRAVITY_CONVERSATION_ID",), parent=("ANTIGRAVITY_ROOT_CONVERSATION_ID",))`,
  so `wio describe config` also lists it among built-in log harnesses and
  explicit `[log.harnesses.antigravity]` config replaces it.
- `identify(log, environment, stdio) -> SessionIdentity` resolves `antigravity`
  through the plain environment-variable lookup in
  [identify.py](../../../../src/wio/log/identify.py), recording set ids in
  `Envelope.ids` and deriving `parent` when it differs from `session`.

## Constraints

- Existing `claude-code` and `codex` harness definitions and their relative
  order do not change.

## Acceptance criteria

### **AC-1** An agy session is detected, configured, and resolvable among harnesses

`wio` provides `antigravity` as a built-in harness in `Log.harnesses`, lists it
in config and `wio describe config`, allows config overrides, and resolves
multi-harness ambiguity via preference.

#### Top-level conversation

- **Given** only `ANTIGRAVITY_CONVERSATION_ID` is set to `c1`.
- **When** `identify` runs or a command records a log event.
- **Then** the identity and event name harness `antigravity`, session `c1`,
  `parent` as `None`, and `ids["ANTIGRAVITY_CONVERSATION_ID"] == "c1"`.

#### Listed in config and describe

- **Given** no `[log.harnesses.antigravity]` override in config.
- **When** `wio config show log.harnesses` and `wio describe config` run.
- **Then** `wio config show log.harnesses` outputs both
  `log.harnesses.antigravity.parent` as `["ANTIGRAVITY_ROOT_CONVERSATION_ID"]`
  (`# default`) and `log.harnesses.antigravity.session` as
  `["ANTIGRAVITY_CONVERSATION_ID"]` (`# default`), and `wio describe config`
  lists `antigravity, claude-code, codex` as the built-in log harnesses.

#### Config override replaces built-in definition

- **Given** `.agents/wio/config.toml` defines `[log.harnesses.antigravity]` with
  `session = ["CUSTOM_AGY_ID"]` and `parent = []`.
- **When** `wio config show log.harnesses` and `identify` run with
  `CUSTOM_AGY_ID="c9"`.
- **Then** `antigravity` uses `CUSTOM_AGY_ID` with empty `parent`, and
  `ANTIGRAVITY_CONVERSATION_ID` alone no longer matches `antigravity`.

#### Multi-harness resolution and ordering

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c1"` and `CLAUDE_CODE_SESSION_ID="s1"`
  are both set.
- **When** `identify` runs without preference, with
  `log.prefer_harness = ["antigravity"]`, and with
  `WIO_PREFER_HARNESS=claude-code`.
- **Then** `matches` is `("antigravity", "claude-code")` in all cases, `harness`
  is `None` without preference, `"antigravity"` when `log.prefer_harness`
  prefers it, and `"claude-code"` when `WIO_PREFER_HARNESS` overrides it.

### **AC-2** Subagent records root as parent when distinct from session

When `ANTIGRAVITY_ROOT_CONVERSATION_ID` differs from
`ANTIGRAVITY_CONVERSATION_ID`, `identify` and logged events record it as
`parent`; when both match, `parent` is `None`.

#### Subagent with distinct root conversation

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c2"` and
  `ANTIGRAVITY_ROOT_CONVERSATION_ID="c1"`.
- **When** `identify` runs or a command records a log event.
- **Then** the identity and event record `harness = "antigravity"`,
  `session = "c2"`, `parent = "c1"`,
  `ids["ANTIGRAVITY_CONVERSATION_ID"] == "c2"`, and
  `ids["ANTIGRAVITY_ROOT_CONVERSATION_ID"] == "c1"`.

#### Root equals current

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c1"` and
  `ANTIGRAVITY_ROOT_CONVERSATION_ID="c1"`.
- **When** `identify` runs.
- **Then** `session` is `"c1"`, `parent` is `None`, and
  `ids["ANTIGRAVITY_ROOT_CONVERSATION_ID"] == "c1"`.

#### Root set without current conversation

- **Given** `ANTIGRAVITY_ROOT_CONVERSATION_ID="c1"` is set and
  `ANTIGRAVITY_CONVERSATION_ID` is unset.
- **When** `identify` runs.
- **Then** `antigravity` does not match (`harness` is `None`, `matches` is
  `()`), and `ids["ANTIGRAVITY_ROOT_CONVERSATION_ID"] == "c1"`.
