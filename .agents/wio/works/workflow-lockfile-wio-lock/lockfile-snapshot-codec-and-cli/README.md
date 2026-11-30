<!-- wio
id = "33r4rs"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Lockfile snapshot, TOML codec, diffing and CLI (wio lock)

## Purpose

Provide the core `wio.lock` component and CLI commands (`wio lock` and `wio
lock check`) so teams can generate a deterministic `.agents/wio/wio.lock` file
and fail CI when workflow inputs drift from the committed lockfile.

## Goals

- Implement the `wio.lock` component for snapshotting workflow inputs,
  serializing/parsing `.agents/wio/wio.lock` via `tomlkit`, computing
  `lock_id`, and diffing two snapshots.
- Expose `wio lock` and `wio lock check` in `wio.cli`.

## Assumptions

None.

## Mechanisms

- `src/wio/lock/` (registered in [tach.toml](../../../../../tach.toml), which
  enforces package boundaries): snapshot builder, `tomlkit` TOML codec,
  `lock_id` helper, and snapshot differ.
- `src/wio/cli/`: `wio lock` and `wio lock check` subcommands wired to
  `wio.lock` and `wio.io.adapters`.

The internal module layout of `src/wio/lock/` is provisional; the CLI commands
and lockfile TOML schema (`version = 1`) are required.

## Acceptance criteria

### **AC-1** `wio lock` writes a deterministic, versioned `.agents/wio/wio.lock`

Running `wio lock` snapshots the project's workflow inputs into
`.agents/wio/wio.lock` in TOML format with `version = 1`.

- **Given** a repository with `.agents/wio/config.toml`, configured templates,
  configured rulesets, and stages referencing project skills (and optionally
  user-directory skills).
- **When** `wio lock` runs.
- **Then** `.agents/wio/wio.lock` is written (or overwritten) containing:
  - `version = 1`
  - `[config]` with repo-relative `path` and `sha256`
  - `[[templates]]` sorted by `name` with `name`, repo-relative `path`, and
    `sha256`
  - `[[rules]]` covering every rule in every configured ruleset (whether or not
    selected by a layer), sorted by `(ruleset, code)` with `ruleset`, `code`,
    `name`, repo-relative `path`, and `sha256`
  - `[[skills]]` covering every project skill named by a stage (excluding
    user-directory skills), sorted by `name` with `name`, repo-relative `path`,
    and `sha256` over all files in the skill directory
- Running `wio lock` twice with no file changes produces byte-identical output.
- If the config is invalid, `wio lock` fails with a non-zero exit code and does
  not write or overwrite `.agents/wio/wio.lock`.

### **AC-2** `wio lock check` detects drift and exits non-zero

Running `wio lock check` compares `.agents/wio/wio.lock` against the current
working tree and reports any mismatch.

- **Given** a repository whose `.agents/wio/wio.lock` matches the current
  working tree.
- **When** `wio lock check` runs.
- **Then** it exits with status `0`.
- **Given** any change to the config, a template, any rule in a configured
  ruleset (added, removed, or modified), or any referenced project skill, OR a
  missing or malformed `.agents/wio/wio.lock`.
- **When** `wio lock check` runs.
- **Then** it exits with a non-zero status and prints each added, removed, or
  changed entry (or the missing/malformed lockfile error).
