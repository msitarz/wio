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
- JSON-valued environment variables can supply `session` or `parent` fields via
  a validated selector without leaking raw payloads into logged events.

## Glossary

See [the source glossary](../../../../src/wio/GLOSSARY.md) for the shared
definitions of `Harness`, `Harness session`, `Environment`, and `Envelope` that
this Work builds on.

- **Conversation**: one `agy` `Harness session`, identified by a UUID.
- **Root conversation**: the top-level `agy` conversation that a subagent
  descends from.
- **JSON-field selector**: an entry in `Harness.session` or `Harness.parent`
  written as `<ENV_VAR>.<key>[.<key>...]` to read a string field from a
  JSON-object environment variable.

## Non-Goals

- Choosing between inline and file output of `wio describe`, which consumes
  harness detection without changing it.
- Supporting JSON-field selectors in `log.record_env_vars`, which remains a list
  of plain environment variable names.
- Recording any other contents of `ANTIGRAVITY_SOURCE_METADATA`, such as
  `stepIndex` or `tool`, which change on every tool call.

## Assumptions

- **A-1**: `ANTIGRAVITY_CONVERSATION_ID` holds the current conversation's id in
  every `agy` session, subagents included.
- **A-2**: `ANTIGRAVITY_SOURCE_METADATA` is a JSON object whose `conversationId`
  is the current conversation and whose `rootConversationId` is the top-level
  one, and the two differ in a subagent (confirmed one level deep; whether a
  nested subagent gets its direct parent or the top-level conversation is not
  confirmed).
- **A-3**: `agy` sets no plain environment variable for the parent conversation.

## Mechanisms

- `Log.harnesses` (`frozendict[str, Harness]`) gains `"antigravity"` in
  alphabetical order (`antigravity`, `claude-code`, `codex`), defined as
  `Harness(session=("ANTIGRAVITY_CONVERSATION_ID",), parent=("ANTIGRAVITY_SOURCE_METADATA.rootConversationId",))`,
  so `wio describe config` also lists it among built-in log harnesses and
  explicit `[log.harnesses.antigravity]` config replaces it.
- `log.harnesses.<name>.session` and `.parent` accept either a plain variable
  name matching `[A-Za-z_][A-Za-z0-9_]*` or a JSON-field selector matching
  `[A-Za-z_][A-Za-z0-9_]*(?:\.[^.]+)+`, which `wio config check` validates while
  keeping `log.record_env_vars` restricted to plain variable names.
- `identify(log, environment, stdio) -> SessionIdentity` resolves each
  JSON-field selector by traversing the parsed JSON object along the dotted
  keys, recording `ids[selector] = value` only when the extracted value is a
  non-empty `str` and never placing the raw JSON variable into `Envelope.ids`.

## Constraints

- Existing `claude-code` and `codex` harness definitions and their relative
  order do not change.
- Resolving a JSON-field selector never raises or writes a warning to `stderr`
  on missing, malformed, non-object, non-string, or empty values.
- Only extracted string ids appear in `Envelope.ids`, never the raw JSON payload
  of `ANTIGRAVITY_SOURCE_METADATA` or its `tool` / `argumentsJson` fields.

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
  `log.harnesses.antigravity.parent` as
  `["ANTIGRAVITY_SOURCE_METADATA.rootConversationId"]` (`# default`) and
  `log.harnesses.antigravity.session` as `["ANTIGRAVITY_CONVERSATION_ID"]`
  (`# default`), and `wio describe config` lists
  `antigravity, claude-code, codex` as the built-in log harnesses.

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

### **AC-2** Subagent records root as parent without leaking raw metadata

When a JSON-field selector resolves to a non-empty string differing from
`session`, `identify` records it as `parent` and stores only the extracted field
value under the selector key in `Envelope.ids`.

#### Subagent with rootConversationId

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c2"` and
  `ANTIGRAVITY_SOURCE_METADATA` holds JSON with `"rootConversationId": "c1"`
  and a `"tool"` object containing `"argumentsJson"`.
- **When** `identify` runs or a command records a log event.
- **Then** the identity and event record `harness = "antigravity"`,
  `session = "c2"`, `parent = "c1"`,
  `ids["ANTIGRAVITY_SOURCE_METADATA.rootConversationId"] == "c1"`, and neither
  `"ANTIGRAVITY_SOURCE_METADATA"` nor `"argumentsJson"` appears in `ids` or the
  written log line.

#### Root equals current

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c1"` and
  `ANTIGRAVITY_SOURCE_METADATA` has `"rootConversationId": "c1"`.
- **When** `identify` runs.
- **Then** `session` is `"c1"`, `parent` is `None`, and
  `ids["ANTIGRAVITY_SOURCE_METADATA.rootConversationId"] == "c1"`.

#### Nested JSON key path

- **Given** a configured harness selector `"META.nested.parentId"` and `META`
  holds `{"nested": {"parentId": "p1"}}`.
- **When** `identify` runs.
- **Then** `ids["META.nested.parentId"] == "p1"` and `"META"` is absent from
  `ids`.

### **AC-3** Config validation accepts valid selectors and rejects malformed ones

`wio config check` accepts valid JSON-field selectors in
`log.harnesses.<name>.session` and `.parent`, rejects malformed selector syntax
there, and continues to reject selectors in `log.record_env_vars`.

#### Valid selectors pass config check

- **Given** `.agents/wio/config.toml` sets `session = ["VAR_A.id"]` and
  `parent = ["VAR_A.nested.parent"]` under a harness.
- **When** `wio config check` runs.
- **Then** it reports no errors on that harness's `session` or `parent`.

#### Malformed selectors fail config check

- **Given** `log.harnesses.custom.session` or `.parent` contains `".field"`,
  `"VAR."`, `"VAR..field"`, or `"1BAD.field"`.
- **When** `wio config check` runs.
- **Then** it exits `1` with an error diagnostic naming that setting path.

#### record_env_vars rejects selectors

- **Given** `log.record_env_vars` contains
  `"ANTIGRAVITY_SOURCE_METADATA.rootConversationId"`.
- **When** `wio config check` runs.
- **Then** it exits `1` with an error diagnostic on `log.record_env_vars`.

### **AC-4** Unreadable or incomplete JSON selector values are skipped silently

A missing, non-JSON, non-object, missing-key, non-string, or empty-string JSON
selector value is skipped silently like an unset variable without failing,
warning, or blocking fallback to later candidates.

#### Invalid or non-object JSON is skipped silently

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c1"` and `ANTIGRAVITY_SOURCE_METADATA`
  is `"not-json"`, `"null"`, `"123"`, `"[]"`, or `'"str"'`.
- **When** `identify` runs.
- **Then** `harness` is `"antigravity"`, `session` is `"c1"`, `parent` is
  `None`, `"ANTIGRAVITY_SOURCE_METADATA.rootConversationId"` and
  `"ANTIGRAVITY_SOURCE_METADATA"` are absent from `ids`, and `stderr` is empty.

#### Missing key, non-string, or empty field is skipped silently

- **Given** `ANTIGRAVITY_CONVERSATION_ID="c1"` and `ANTIGRAVITY_SOURCE_METADATA`
  is `{}`, `{"rootConversationId": null}`, `{"rootConversationId": 42}`,
  `{"rootConversationId": []}`, or `{"rootConversationId": ""}`.
- **When** `identify` runs.
- **Then** `parent` is `None`,
  `"ANTIGRAVITY_SOURCE_METADATA.rootConversationId"` is absent from `ids`, and
  `stderr` is empty.

#### Session candidate fallback on invalid JSON selector

- **Given** a harness has `session = ["VAR_A.id", "FALLBACK_ID"]`, `VAR_A` is
  invalid JSON (or lacks `"id"`), and `FALLBACK_ID="s2"`.
- **When** `identify` runs.
- **Then** the harness still matches with `session = "s2"` and `"VAR_A.id"` is
  absent from `ids`; if `FALLBACK_ID` is also unset, the harness does not
  match.

## Additional context

`agy` rewrites `ANTIGRAVITY_SOURCE_METADATA` on every tool call with `stepIndex`
and `tool.toolCall.argumentsJson`, so only its conversation ids are stable
enough and safe to record.
