<!-- wio
id = "qpwkxp"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Minimal project initialization (wio init)

## Purpose

Starting a `wio` project currently requires hand-authoring
`.agents/wio/config.toml` before any command can run, so `wio init` writes a
minimal, valid configuration with `[works.defaults.actions]` so users and
agents can begin creating and advancing Works in one command.

## Goals

- `wio init` creates a minimal, deterministic `.agents/wio/config.toml` that
  passes `wio config check` with zero diagnostics and lets template-less Works
  advance immediately through `wio next`, `wio context`, and `wio trailers`.
- `wio init` refuses cleanly without modifying files when
  `.agents/wio/config.toml` already exists or when invoked outside a git
  repository.
- `wio.init` integrates lazily into `wio.cli`, registers in `wio.describe`,
  and respects component boundaries in `tach.toml`.

## Non-Goals

- Supporting `--migrate`, detecting external workflow tools (such as Kiro), or
  adopting existing specification files.
- Scaffolding starter templates, rulesets, skills, Work contracts, or
  `.agents/wio/wio.lock`.
- Providing a `--force` flag to overwrite an existing `.agents/wio/config.toml`.

## Assumptions

- **A-1**: The minimal starter config declares one action `deliver` with
  stages `implement` (`goal`) and `review` (`gate = true`, `session = "fresh"`,
  `goal`) bound through `[works.defaults.actions]` (`deliver = ["implement",
  "review"]`), requiring no templates, rulesets, or skills.
- **A-2**: `wio init` is strictly non-destructive and provides no `--force`
  overwrite flag, matching `wio contracts new` and `wio rules new`.
- **A-3**: `wio init` accepts an optional `--json` flag that writes a
  single-line JSON object `{"path":".agents/wio/config.toml"}` to stdout.

## Mechanisms

- `wio.init` (new component under `src/wio/init/`, registered in
  [tach.toml](../../../../tach.toml), which enforces package boundaries):
  provides `InitSpec`, `InitCommand`, and deterministic minimal config text
  generation using only `wio.io` ports, `wio.formats`, and `wio.errors`.
- `wio.cli.table` ([table.py](../../../../src/wio/cli/table.py), which wires
  CLI subcommands lazily): adds `"init"` to `Component` and `COMMANDS`,
  connecting `InitCommand` to `GitRepository` and `LocalFileSystem`.
- `wio.describe.registry`
  ([registry.py](../../../../src/wio/describe/registry.py), which keeps
  offline command descriptors synchronized with the CLI table): registers the
  `"init"` `CommandDescription` so `wio describe` and
  [test_describe_sync.py](../../../../tests/tooling/test_describe_sync.py)
  (which enforces CLI-to-descriptor sync) stay aligned.

The new `wio.init` component boundary in `tach.toml`, CLI invocation
`wio init [--json]`, non-destructive refusal behavior, and valid minimal config
output are required; internal module layout inside `src/wio/init/` and the
exact prose wording of starter stage goals and comments in the generated TOML
are provisional.

## Constraints

- `wio.init` must follow the ports-and-adapters dependency rules in
  [src/wio/README.md](../../../../src/wio/README.md) (which defines the
  package dependency graph) and [tach.toml](../../../../tach.toml) (which
  enforces package isolation): it imports no sibling component under `src/wio/`
  and accesses the repository and filesystem solely through `wio.io` ports;
  verified at the Work level by `tach check` and unit tests in
  `tests/unit/init/`.
- Generated `.agents/wio/config.toml` content must be deterministic (no
  timestamps, LF line endings, single trailing newline) and byte-identical
  across repeated runs; verified at the Work level by unit tests in
  `tests/unit/init/`.

## Visuals

Checked against `1be7443`. Only affected packages are shown; proposed additions
are marked `(new)` and modified packages `(changed)`.

### Before (`1be7443`)

```mermaid
flowchart LR
    cli["wio.cli"]
    describe["wio.describe"]
    ioadapters["wio.io.adapters"]
    io["wio.io"]
    formats["wio.formats"]
    errors["wio.errors"]
    cli --> describe
    cli --> ioadapters
    ioadapters --> io
    describe --> formats
    describe --> errors
```

### After (proposed)

```mermaid
flowchart LR
    cli["wio.cli (changed)"]
    init["wio.init (new)"]
    describe["wio.describe (changed)"]
    ioadapters["wio.io.adapters"]
    io["wio.io"]
    formats["wio.formats"]
    errors["wio.errors"]
    cli --> init
    cli --> describe
    cli --> ioadapters
    ioadapters --> io
    init -- "ports" --> io
    init --> formats
    init --> errors
    describe --> formats
    describe --> errors
```

## Acceptance criteria

### **AC-1** `wio init` writes a minimal valid config usable immediately

Running `wio init [--json]` (via `describe() -> InitSpec` and
`InitCommand.run(self, args: Namespace, stdio: Stdio) -> int` in `wio.init`)
inside a git repository without `.agents/wio/config.toml` creates the minimal
config file (creating `.agents/wio/` as needed) and exits `0`.

- **Given** a git repository with no `.agents/wio/config.toml`.
- **When** `wio init` runs.
- **Then** `.agents/wio/config.toml` is written with LF line endings and
  declares `[actions.deliver]`, `[stages.implement]` (with `goal`),
  `[stages.review]` (with `gate = true`, `session = "fresh"`, `goal`), and
  `[works.defaults.actions]` setting `deliver = ["implement", "review"]`.
- **And** `wio config check` exits `0` with zero diagnostics (no errors and no
  warnings).
- **And** creating a bare Work via `wio contracts new --title "First work"`
  passes `wio contracts check` (`0`), causes `wio next` to propose
  `deliver / implement`, and allows `wio context <id> deliver implement` and
  `wio trailers <id> deliver implement` to exit `0`.
- **And** stdout prints `Created .agents/wio/config.toml.\n` in text mode, or
  single-line JSON `{"path":".agents/wio/config.toml"}\n` (encoded with
  `wio.formats.encode_json`) when `--json` is passed.

### **AC-2** `wio init` refuses existing config, invalid flags, and non-repo dirs

`wio init` never overwrites an existing configuration and fails cleanly with
exit code `2` and empty stdout whenever preconditions are not met.

- **Given** `.agents/wio/config.toml` already exists (as a regular file,
  directory, or symbolic link).
- **When** `wio init` or `wio init --json` runs.
- **Then** `InitCommand` raises `WioError` (exiting `2`), prints an error
  naming `.agents/wio/config.toml` on stderr, writes nothing to stdout, and
  leaves the existing path untouched.
- **Given** the working directory is outside any git repository.
- **When** `wio init` runs.
- **Then** it exits `2` with a repository error on stderr, writes nothing to
  stdout, and creates no `.agents/wio/` directory.
- **Given** an unsupported option such as `--migrate` or `--force`.
- **When** `wio init` runs.
- **Then** argument parsing rejects the flag and exits `2`.

### **AC-3** `wio.init` is wired lazily into `wio.cli`, `wio.describe`, and `tach`

`wio.cli.table`, `wio.describe.registry`, and `tach.toml` register `wio.init`
so the command is discoverable offline and stays isolated from sibling
components.

- `wio.cli.table.Component` includes `"init"`, `wio.cli.table.COMMANDS`
  includes `component_entry("init", ...)` with lazy import of `InitCommand`,
  and [tach.toml](../../../../tach.toml) declares `wio.init` with
  `depends_on = ["wio.models", "wio.formats", "wio.io", "wio.env", "wio.ports",
  "wio.errors"]` and adds `"wio.init"` to `wio.cli` and `tests.unit` /
  `tests.integration`.
- `wio describe` lists `init`, `wio describe init` documents
  `wio init [--json]` and its non-overwrite invariant, and
  `pytest tests/tooling/test_describe_sync.py` and `tach check` exit `0`.

## Additional context

- Original candidate notes live in
  [docs/v0.2-scope.md](../../../../docs/v0.2-scope.md) (which lists `wio init`
  under onboarding candidates) and
  [docs/concepts.md](../../../../docs/concepts.md#15-open-points) (which
  explains `[works.defaults.actions]` for template-less contracts).
