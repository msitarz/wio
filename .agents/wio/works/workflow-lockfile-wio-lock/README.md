<!-- wio
id = "fptv93"
template = "feature.parent"
roots = ["@descendants"]
depends_on = []
-->

# Workflow lockfile (wio.lock)

## Purpose

Workflow definitions (`.agents/wio/config.toml`, templates, rules, and project
skills) can change silently between sessions or pull requests, so
`.agents/wio/wio.lock` provides a deterministic, diffable workflow snapshot
that lets CI catch unreviewed drift and lets `wio context` warn on divergence
and record a `lock_id` in the event log.

## Goals

- Generate and update `.agents/wio/wio.lock` on demand with `wio lock`.
- Detect and report drift between `.agents/wio/wio.lock` and the working tree
  with `wio lock check` (for CI) and as a non-blocking warning in `wio context`
  when a lockfile is present.
- Record a deterministic `lock_id` in every `context` event when
  `.agents/wio/wio.lock` is present, so sessions can be correlated to the exact
  workflow snapshot they ran under.

## Glossary

- **Lockfile**: `.agents/wio/wio.lock`, a versioned (`version = 1`) TOML file
  recording the project's workflow inputs (`config`, `templates`, `rules`, and
  project `skills`) and their content hashes.
- **Lock id**: The first 12 lower-case hexadecimal digits of the SHA-256 of the
  UTF-8 bytes of the serialized lockfile (the same convention as `bundle_id` in
  [identity.py](../../../../src/wio/context/identity.py), which defines how
  content identities are hashed).
- **Project skill**: A skill resolved from inside the repository's own skill
  directories (excluding user-level or global harness skill directories).

## Non-Goals

- Locking skills found in user-level or global harness directories (e.g.
  `~/.agents/`).
- Recording provenance of copied rulesets or personal workflow overlays
  (deferred to later releases).
- Blocking `wio context` when the lockfile is missing or out of sync; `wio
  context` only warns, and only when `.agents/wio/wio.lock` exists.
- An evaluation harness comparing runs across lockfiles.

## Assumptions

- **A-1**: `tomlkit` (already a runtime dependency in
  [pyproject.toml](../../../../pyproject.toml), which lists project
  dependencies) is sufficient for deterministic TOML serialization and parsing
  of `.agents/wio/wio.lock`.
- **A-2**: Hashing all files inside a project skill directory in sorted
  relative-path order (including relative path and file bytes) uniquely
  identifies the skill's content across platforms.

## Mechanisms

- `wio.lock` (new component under `src/wio/lock/`, registered in
  [tach.toml](../../../../tach.toml), which enforces package boundaries):
  computes workflow snapshots, serializes/parses `.agents/wio/wio.lock` via
  `tomlkit`, computes `lock_id`, and diffs snapshots.
- `wio.cli` (composition root): exposes `wio lock` and `wio lock check`, and
  wires the lock-check port into `wio.context`.
- `wio.context` and `wio.log`: consume the lock-check port to emit drift
  warnings and record `lock_id` on `context` events.

The internal module layout of `src/wio/lock/` is provisional; the CLI
commands, lockfile TOML schema (`version = 1`), and component boundary in
`tach.toml` are required.

## Constraints

- `wio.lock` must follow the ports-and-adapters dependency rules in
  [src/wio/README.md](../../../../src/wio/README.md) (which defines the
  package dependency graph): it imports no other component under `src/wio/`
  and accesses files only through `wio.io` ports. Verified by `tach` in
  `make check`.
- `wio.lock` serialization must be deterministic across runs and platforms
  (sorted keys/entries, normalized POSIX relative paths, LF line endings) so
  unchanged inputs always produce byte-identical output and the same `lock_id`.
  Verified at the Work level by unit tests in `tests/unit/lock/`.

## Visuals

Checked against `f4aa454`. Only the affected packages are shown; proposed
additions are marked `(new)` and modified packages `(changed)`.

### Before (`f4aa454`)

```mermaid
flowchart LR
    cli["wio.cli"]
    context["wio.context"]
    log["wio.log"]
    io["wio.io"]
    cli --> context
    cli --> log
    context -- "ports" --> io
    log -- "ports" --> io
```

### After (proposed)

```mermaid
flowchart LR
    cli["wio.cli (changed)"]
    lock["wio.lock (new)"]
    context["wio.context (changed)"]
    log["wio.log (changed)"]
    io["wio.io"]
    cli --> lock
    cli --> context
    cli --> log
    lock -- "ports" --> io
    context -- "ports" --> io
    log -- "ports" --> io
```

## Acceptance criteria

### **AC-1** End-to-end lock, drift detection, and session correlation work together

Locking a repository, modifying a workflow input, running `wio context`, and
re-locking work seamlessly across `wio lock`, `wio context`, and `wio.log`.

- **Given** a repository with a valid wio workflow and no
  `.agents/wio/wio.lock`.
- **When** `wio context <work> <action> <stage>` and `wio lock check` run
  before any lockfile exists.
- **Then** `wio context` succeeds with no lockfile warning and omits `lock_id`
  from the `context` event, and `wio lock check` exits non-zero.
- **When** `wio lock` runs, followed by `wio lock check` and `wio context <work>
  <action> <stage>`.
- **Then** `wio lock check` exits `0`, `wio context` emits no lockfile warning,
  and the recorded `context` event carries the `lock_id` of
  `.agents/wio/wio.lock`.
- **When** any workflow input (config, template, rule in a configured ruleset,
  or referenced project skill) is modified without re-running `wio lock`.
- **Then** `wio lock check` exits non-zero naming the change, and `wio context`
  warns naming the same change while still compiling the bundle and exiting `0`.
- **When** `wio lock` runs again.
- **Then** `wio lock check` exits `0` again and the next `wio context` event
  records the new `lock_id`.

## Additional context

- Original design notes live in
  [docs/concepts.md](../../../../docs/concepts.md#15-open-points) (which
  describes the lockfile motivation and long-term role in evaluation).
- Deferred roadmap notes live in
  [docs/v0.2-scope.md](../../../../docs/v0.2-scope.md) (which currently lists
  the lockfile under v0.3+ candidates alongside user-skill and overlay locking).
