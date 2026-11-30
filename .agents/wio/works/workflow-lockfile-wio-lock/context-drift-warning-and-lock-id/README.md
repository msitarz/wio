<!-- wio
id = "4g04q6"
template = "feature.leaf"
roots = ["wio"]
depends_on = ["33r4rs"]
-->

# Context drift warning and lock_id in event log

## Purpose

Integrate `.agents/wio/wio.lock` into `wio context` and `wio.log` so agents and
humans are warned when compiling a bundle against a drifted workflow, and every
`context` event records the `lock_id` it ran under.

## Goals

- Emit a non-blocking drift warning in `wio context` when `.agents/wio/wio.lock`
  exists and is out of sync (or malformed).
- Record `lock_id` on `context` events in `wio.log` when a valid
  `.agents/wio/wio.lock` is present.

## Assumptions

None.

## Mechanisms

- `src/wio/context/`: optional lock-check port wired by `wio.cli` to inspect
  `.agents/wio/wio.lock` before compiling a bundle.
- `src/wio/log/`: optional `lock_id: str | None` field on `context` events.
- `src/wio/cli/`: wires `wio.lock` into `wio.context` via the port without
  introducing a direct dependency between components.

The port signature and placement between `wio.cli` and `wio.context` are
provisional; keeping `wio.context` and `wio.log` decoupled from `wio.lock` and
recording `lock_id` on `context` events are required.

## Acceptance criteria

### **AC-1** `wio context` warns on drift without blocking when a lockfile exists

Compiling a bundle warns when `.agents/wio/wio.lock` is out of sync, while
remaining silent when no lockfile exists and never blocking compilation.

- **Given** `.agents/wio/wio.lock` does not exist, or exists and matches the
  working tree.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** no lockfile warning is emitted and the bundle compiles normally.
- **Given** `.agents/wio/wio.lock` exists and differs from the working tree (or
  is malformed).
- **When** `wio context <work> <action> <stage>` runs.
- **Then** a warning naming what changed (or that the lockfile could not be
  read) is emitted, and the bundle still compiles and is returned with exit
  status `0`.

### **AC-2** `context` events record `lock_id` when `.agents/wio/wio.lock` exists

Every `context` event written to the event log records the 12-character hex
`lock_id` of `.agents/wio/wio.lock` when a valid lockfile is present.

- **Given** a valid `.agents/wio/wio.lock`.
- **When** `wio context <work> <action> <stage>` runs.
- **Then** the emitted `context` event includes `lock_id` equal to the first 12
  lower-case hex digits of the SHA-256 of `.agents/wio/wio.lock`'s UTF-8 bytes.
- **Given** no `.agents/wio/wio.lock` (or an unreadable/malformed one).
- **When** `wio context <work> <action> <stage>` runs.
- **Then** `lock_id` is omitted (or `None`) and the event is still written.
