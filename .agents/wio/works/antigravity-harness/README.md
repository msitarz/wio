<!-- wio
id = "gekc3y"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Antigravity harness support

## Purpose

wio recognizes Antigravity CLI (`agy`) sessions as a harness, so its event log
records the session and its parent like it does for Claude Code and Codex.

## Goals

- A built-in `antigravity` harness identifies the current `agy` conversation.
- A subagent conversation is linked to its root conversation in the log, which
  is the parent for a first-level subagent.

## Glossary

- **Conversation**: one `agy` session, identified by a UUID, which is the
  harness's session.
- **Root conversation**: the top-level conversation that a subagent descends
  from.

## Non-Goals

- Choosing between inline and file output of `wio describe`, which another Work
  owns and which only consumes harness detection.
- Recording the other contents of `ANTIGRAVITY_SOURCE_METADATA`, such as the
  step index or the tool call, which change on every command.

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

- `log.harnesses.<name>.session` and `.parent` are lists of variable names;
  this Work lets an entry also address a field of a JSON-valued variable, so
  that `rootConversationId` of `ANTIGRAVITY_SOURCE_METADATA` can be the parent.
- A built-in `antigravity` harness joins `claude-code` and `codex`, with
  `ANTIGRAVITY_CONVERSATION_ID` as its session, and config can override it.

## Constraints

- A malformed or missing JSON value is skipped like an unset variable, and
  never fails a command.
- Existing harness definitions and their lookup order do not change.
- Only the conversation ids are logged, never the tool call arguments that the
  metadata carries.

## Acceptance criteria

### **AC-1** An agy session is detected as a harness

When `ANTIGRAVITY_CONVERSATION_ID` is set, wio resolves the `antigravity`
harness and the conversation id as the session.

#### Top-level conversation

- **Given** only `ANTIGRAVITY_CONVERSATION_ID` is set.
- **When** a command records a log event.
- **Then** the event names harness `antigravity`, that session, and no parent.

#### Listed in config

- **Given** no config overrides.
- **When** `wio config show log.harnesses` runs.
- **Then** it lists `antigravity` with its session variable as a default.

### **AC-2** A subagent conversation records its parent

When the metadata's `rootConversationId` differs from the current conversation,
the event records the root conversation as the parent.

#### Subagent

- **Given** `ANTIGRAVITY_CONVERSATION_ID` is `c2` and the metadata's
  `rootConversationId` is `c1`.
- **When** a command records a log event.
- **Then** the event records session `c2` and parent `c1`.

#### Root equals current

- **Given** the metadata's `rootConversationId` equals the current conversation.
- **When** a command records a log event.
- **Then** the event records no parent.

### **AC-3** Unreadable metadata is ignored

A missing, non-JSON or incomplete `ANTIGRAVITY_SOURCE_METADATA` never changes
the exit code of a command.

#### Malformed metadata

- **Given** `ANTIGRAVITY_SOURCE_METADATA` is not valid JSON.
- **When** any wio command runs.
- **Then** it behaves as if the variable were unset, and the session is still
  recorded from `ANTIGRAVITY_CONVERSATION_ID`.

## Additional context

`agy` rewrites `ANTIGRAVITY_SOURCE_METADATA` for every tool call, with the step
index and the tool call id, so only its conversation ids are stable enough to
record.
