<!-- wio
id = "6xt0k5"
template = "feature.leaf"
roots = ["wio", "repo"]
depends_on = []
-->

# Scaffold starter skills from wio init

## Purpose

New repositories initialized with `wio init` need the repo-agnostic starter
skills immediately available so teams can generate a stage-tailored
`wio-define` skill, explore their workflow, analyze past sessions, and tune
their workflow without copying skill files by hand.

## Goals

- Running `wio init` writes `.agents/wio/config.toml` together with the four
  repo-agnostic starter skills under `.agents/skills/` by default, while
  `--no-skills` opts out to config-only initialization.
- Initializing under an active `claude-code` harness or with
  `--skills-symlink-claude` creates per-skill relative symbolic links under
  `.claude/skills/` pointing to `.agents/skills/`.
- Existing files, directories, or symbolic links at any planned target or
  conflicting parent path cause `wio init` to refuse before writing anything.
- Built wheels ship the four starter skills offline and stay byte-identical to
  the repository's `.agents/skills/` copies.
- CLI help and `wio describe` accurately document the expanded `wio init`
  flags, skill scaffolding, and Claude symlink behavior.

## Non-Goals

- Changing the contents of the minimal `.agents/wio/config.toml` produced by
  `minimal_config()`.
- Adding a `--force`, `--overwrite`, or incremental update mode for
  repositories that already contain `.agents/wio/config.toml`.
- Bundling repository-specific skills (`wio-define`, `wio-deliver`) or adding
  special-case `CLAUDECODE` environment-variable detection outside the built-in
  `claude-code` harness definition.
- Creating symlinks for harnesses other than `claude-code` or adding `--json`
  output to `wio init`.

## Assumptions

None.

## Mechanisms

- Bundled package data under `src/wio/init/skills/<name>/SKILL.md` loaded via
  `importlib.resources.files` in a typed `src/wio/init/skills.py` /
  `skills.pyi` module (provisional internal layout; required offline wheel
  bundling) supplies the four starter skill payloads.
- [`src/wio/formats/delivery.py`](../../../../src/wio/formats/delivery.py),
  which centralizes harness matching and `WIO_PREFER_HARNESS` selection, adds
  `resolve_active_harness` (required interface) so `wio.init` reuses built-in
  harness detection without duplicating it.
- [`src/wio/io/ports.pyi`](../../../../src/wio/io/ports.pyi) and
  [`src/wio/io/adapters.py`](../../../../src/wio/io/adapters.py), which define
  and implement the shared `FileSystem` port, add `FileSystem.symlink`
  (required interface) for creating relative symbolic links behind the port
  boundary.
- [`src/wio/init/__init__.py`](../../../../src/wio/init/__init__.py),
  [`src/wio/init/command.py`](../../../../src/wio/init/command.py), and
  [`src/wio/cli/table.py`](../../../../src/wio/cli/table.py), which own `wio
  init` flag parsing, port wiring, and execution, wire `Environment` into
  `InitCommand` and orchestrate conflict checking, writes, and output.
- [`src/wio/describe/registry.py`](../../../../src/wio/describe/registry.py),
  which holds offline command guidance, keeps `wio describe init` aligned with
  `InitSpec`.
- [`tests/packaging/test_build.py`](../../../../tests/packaging/test_build.py)
  and a new parity test under `tests/tooling/` (provisional filename), which
  guard built artifacts and repository invariants, verify wheel skill bundling
  and byte-for-byte sync with `.agents/skills/`.

## Constraints

- **Component isolation:** `wio.init` imports only its allowed dependencies in
  [`tach.toml`](../../../../tach.toml) (`wio.models`, `wio.formats`, `wio.io`,
  `wio.env`, `wio.ports`, `wio.errors`) and no sibling components; verified by
  this Work via `tach check`.
- **Offline determinism:** Starter skill loading and `wio init` execution
  perform zero network I/O, embed no timestamps, and write deterministic UTF-8
  LF text with a single trailing newline; verified by this Work via unit tests
  in `tests/unit/init/`, acceptance tests in `tests/acceptance/init/`, and
  isolated wheel tests in `tests/packaging/test_build.py`.
- **Wheel hygiene:** Built wheels continue to contain only files under `wio/`
  and `.dist-info/` with no `README.md`, `GLOSSARY.md`, dotfiles, or editor
  junk; verified by this Work via `tests/packaging/test_build.py`.
- **Repository quality gates:** All touched Python, stub, and Markdown files
  pass strict `pyrefly`, `ruff`, `complexipy` (`<= 7`), `jscpd`, `rumdl`,
  `typos`, `wio check`, and `pytest --cov` (`>= 95%` branch coverage);
  verified by this Work via `make check` and `make slow`.

## Visuals

Checked against `main` (`2aa75a4`).

### Before

```mermaid
flowchart LR
    CLI["cli/table._init"] --> CMD["init.InitCommand"]
    REPO["io.Repository"] --> CMD
    FS["io.FileSystem"] --> CMD
    TMPL["init.template.minimal_config"] --> CMD
    CMD --> CFG[".agents/wio/config.toml"]
```

### After

```mermaid
flowchart LR
    CLI["cli/table._init (changed)"] --> CMD["init.InitCommand (changed)"]
    REPO["io.Repository"] --> CMD
    FS["io.FileSystem (changed: +symlink)"] --> CMD
    ENV["env.Environment (added)"] --> CMD
    TMPL["init.template.minimal_config"] --> CMD
    SKILLS["init.skills.starter_skills (added)"] --> CMD
    DATA["init/skills/*/SKILL.md (added)"] --> SKILLS
    HARNESS["formats.delivery.resolve_active_harness (added)"] --> CMD
    CMD --> CFG[".agents/wio/config.toml"]
    CMD --> OUTSKILLS[".agents/skills/*/SKILL.md (added)"]
    CMD --> CLAUDELINK[".claude/skills/* relative symlinks (added)"]
```

## Acceptance criteria

### **AC-1** Default `wio init` scaffolds starter config and all four starter skills

Running `wio init` with no flags writes `.agents/wio/config.toml` and all four
repo-agnostic starter skills under `.agents/skills/` in sorted order and
reports each created path on `stdout`.

Required boundary contract (internal module/helper names under `wio.init`
other than public exports are provisional):

```python
STARTER_SKILLS_DIR: str = ".agents/skills"
CLAUDE_SKILLS_DIR: str = ".claude/skills"
STARTER_SKILL_NAMES: tuple[str, ...] = (
    "wio-analyse",
    "wio-define-meta",
    "wio-guide",
    "wio-workflow-tune",
)


@dataclass(frozen=True)
class StarterSkill:
    name: str
    path: str
    content: str


def starter_skills() -> tuple[StarterSkill, ...]: ...
```

`starter_skills()` returns all four starter skills sorted by `name`, each with
repo-relative POSIX `path` `.agents/skills/<name>/SKILL.md` and deterministic
UTF-8 LF `content` ending with a single newline.

#### Default initialization in an empty git repository

- **Given** an empty git repository with no `.agents/` directory and no
  `claude-code` session variable in the environment.
- **When** `wio init` runs.
- **Then** it exits `0` with empty `stderr`, creates `.agents/wio/config.toml`
  and all four starter skills (`wio-analyse`, `wio-define-meta`, `wio-guide`,
  `wio-workflow-tune`) at `.agents/skills/<name>/SKILL.md` (UTF-8 LF, single
  trailing newline), creates no `.claude/` directory, prints exact `stdout`
  lines (`Initialized .agents/wio/config.toml.` followed by
  `Initialized .agents/skills/<name>/SKILL.md.` in sorted order),
  `wio config check --json` reports `[]`, and a bare Work created with
  `wio contracts new` advances through `deliver/implement`.

### **AC-2** `--no-skills` scaffolds only `.agents/wio/config.toml`

Passing `--no-skills` writes only `.agents/wio/config.toml` and suppresses
both starter skill creation and Claude symlinks, preserving single-line
minimal initialization output.

#### Config-only initialization

- **Given** an empty git repository with no `.agents/` directory.
- **When** `wio init --no-skills` runs.
- **Then** it exits `0`, writes only `.agents/wio/config.toml`, creates neither
  `.agents/skills/` nor `.claude/`, prints exact `stdout`
  `Initialized .agents/wio/config.toml.\n`, and writes empty `stderr`.

#### Opt-out suppresses active `claude-code` symlinking

- **Given** an empty git repository and `CLAUDE_CODE_SESSION_ID` set in the
  environment.
- **When** `wio init --no-skills` runs.
- **Then** it exits `0`, writes only `.agents/wio/config.toml`, creates neither
  `.agents/skills/` nor `.claude/`, prints exact `stdout`
  `Initialized .agents/wio/config.toml.\n`, and writes empty `stderr`.

### **AC-3** Claude harness or `--skills-symlink-claude` adds skill symlinks

When starter skills are enabled and either `--skills-symlink-claude` is passed
or shared built-in harness resolution selects `"claude-code"`, `wio init`
creates per-skill relative symbolic links `.claude/skills/<name>` pointing to
`../../.agents/skills/<name>` for all four starter skills and lists them on
`stdout`.

Required interfaces:

```python
# wio.formats.delivery
def resolve_active_harness(
    log: Log, getenv: Callable[[str], str | None]
) -> str | None: ...


# wio.io.ports.FileSystem
def symlink(self, path: Path, target: Path) -> None: ...


# wio.init.command.InitCommand
class InitCommand:
    repository: Repository
    files: FileSystem
    environment: Environment
```

- `resolve_active_harness` returns the sole matched harness name from
  `log.harnesses`, or the first preferred match via `WIO_PREFER_HARNESS` /
  `log.prefer_harness` when multiple harnesses match, or `None` when unmatched
  or ambiguous, using the same presence semantics (`getenv(var) is not None`)
  as `resolve_delivery_thresholds` and emitting no warnings.
- `FileSystem.symlink` creates parent directories as needed and creates a
  symbolic link at `path` whose stored link target is `target` verbatim;
  read-only `FileSystem` views refuse with `PermissionError` matching
  `write_text`.
- `InitCommand` checks
  `resolve_active_harness(Log(), self.environment.get) == "claude-code"` using
  default `Log()` without reading any config file.

#### Explicit `--skills-symlink-claude` without harness environment variables

- **Given** an empty git repository with no harness environment variables set.
- **When** `wio init --skills-symlink-claude` runs.
- **Then** it exits `0`, writes `.agents/wio/config.toml` and all four starter
  skills, creates relative symlinks `.claude/skills/<name>` with exact link
  target `../../.agents/skills/<name>` that resolve to each created skill
  directory, and appends
  `Symlinked .claude/skills/<name> -> ../../.agents/skills/<name>.` in sorted
  skill order to `stdout`.

#### Automatic detection via `CLAUDE_CODE_SESSION_ID`

- **Given** an empty git repository with `CLAUDE_CODE_SESSION_ID` set in the
  environment and no other harness session variable set.
- **When** `wio init` runs without `--skills-symlink-claude`.
- **Then** it exits `0` and creates the same four relative symlinks under
  `.claude/skills/` and prints the same `Symlinked ...` lines as
  `--skills-symlink-claude`.

#### Nested harness environments honor `WIO_PREFER_HARNESS`

- **Given** an empty git repository with both `CLAUDE_CODE_SESSION_ID` and
  `ANTIGRAVITY_CONVERSATION_ID` set in the environment.
- **When** `wio init` runs with `WIO_PREFER_HARNESS` unset or set to
  `antigravity`, versus set to `claude-code`.
- **Then** unset or `antigravity` creates no `.claude/skills/` symlinks (unless
  `--skills-symlink-claude` is passed), whereas `WIO_PREFER_HARNESS=claude-code`
  creates all four relative symlinks under `.claude/skills/`.

#### Existing unrelated entries in `.claude/skills/` are preserved

- **Given** an empty git repository that already contains an unrelated
  directory `.claude/skills/custom/SKILL.md`.
- **When** `wio init --skills-symlink-claude` runs.
- **Then** it exits `0`, creates the four starter skill symlinks alongside
  `.claude/skills/custom`, and leaves `.claude/skills/custom/SKILL.md`
  untouched.

### **AC-4** Invalid inputs and existing targets fail fast with no writes

`wio init` refuses invalid flag combinations, unsupported flags, non-repository
directories, and any pre-existing file, directory, or symbolic link (valid or
broken) at any planned target or non-directory parent path before writing any
file or symlink, exiting `2` with empty `stdout` and an error on `stderr`.

#### Mutually exclusive flags

- **Given** any directory.
- **When** `wio init --no-skills --skills-symlink-claude` runs.
- **Then** argument parsing rejects the combination with exit `2`, empty
  `stdout`, an error on `stderr`, and no files or symlinks created.

#### Unsupported flags remain rejected

- **Given** an unsupported flag (`--migrate`, `--force`, or `--json`).
- **When** `wio init <flag>` runs.
- **Then** it exits `2` with empty `stdout` and an error on `stderr`.

#### Outside a git repository

- **Given** a directory outside any git repository.
- **When** `wio init` runs (with or without `--no-skills` or
  `--skills-symlink-claude`).
- **Then** it exits `2`, prints empty `stdout`, names the git repository error
  on `stderr`, and creates neither `.agents/` nor `.claude/`.

#### Pre-existing `.agents/wio/config.toml`

- **Given** a git repository where `.agents/wio/config.toml` already exists as
  a regular file, directory, valid symlink, or broken symlink.
- **When** `wio init` runs.
- **Then** it exits `2`, prints empty `stdout`, names `.agents/wio/config.toml`
  on `stderr`, leaves that target untouched, and creates no `.agents/skills/`
  or `.claude/skills/` entries.

#### Pre-existing starter skill path or non-directory `.agents/skills` parent

- **Given** a git repository without `.agents/wio/config.toml` where one of
  `.agents/skills/<name>` already exists (regular file, directory, valid
  symlink, or broken symlink), or `.agents/skills` (or `.agents`) is a regular
  file or symlink.
- **When** `wio init` runs (without `--no-skills`).
- **Then** it exits `2`, prints empty `stdout`, names the conflicting path on
  `stderr`, leaves the existing path untouched, and creates neither
  `.agents/wio/config.toml` nor any other skill files or symlinks.

#### Pre-existing Claude symlink target or non-directory `.claude` parent

- **Given** a git repository without `.agents/wio/config.toml` where one of
  `.claude/skills/<name>` already exists (regular file, directory, valid
  symlink, or broken symlink), or `.claude` or `.claude/skills` is a regular
  file or symlink.
- **When** `wio init` runs with symlinking enabled (`--skills-symlink-claude`
  or active `claude-code` harness) versus disabled.
- **Then** when symlinking is enabled it exits `2`, prints empty `stdout`,
  names the conflicting path on `stderr`, leaves it untouched, and creates zero
  files or symlinks; when symlinking is disabled, `.claude/` conflicts do not
  block `wio init`.

### **AC-5** Wheels bundle starter skills in sync with `.agents/skills/`

Built wheels include all four starter skill files under `wio/init/skills/` so
an isolated wheel install initializes external repositories offline, and a
tooling test prevents drift between `.agents/skills/` and the bundled copies.

#### Isolated wheel executes `wio init` outside this repository

- **Given** the built wheel installed in an isolated environment and fresh git
  repositories outside this repository.
- **When** the installed `wio init`, `wio init --no-skills`, and
  `wio init --skills-symlink-claude` run in separate repositories.
- **Then** the wheel contains `wio/init/skills/<name>/SKILL.md` for all four
  starter skills, default `wio init` creates `config.toml` and all four skills
  passing `wio config check`, `--no-skills` creates only `config.toml`, and
  `--skills-symlink-claude` creates valid relative symlinks resolving to each
  skill directory.

#### Repository and bundled starter skills stay byte-identical

- **Given** `.agents/skills/<name>/SKILL.md` and
  `src/wio/init/skills/<name>/SKILL.md` for every name in
  `STARTER_SKILL_NAMES`.
- **When** the tooling parity test runs.
- **Then** every bundled starter skill file matches its `.agents/skills/`
  counterpart byte-for-byte.

### **AC-6** CLI help and `wio describe` reflect the updated `wio init` interface

`wio init --help`, `wio describe`, and `wio describe init` accurately document
default starter-skill scaffolding, `--no-skills`, `--skills-symlink-claude`,
`claude-code` auto-symlinking, and all-or-nothing non-overwrite behavior.

- `wio init --help` lists `--no-skills` and `--skills-symlink-claude` and
  exits `0`.
- `wio describe init` (text and `--json`) documents the updated `wio init`
  forms, options, and non-overwrite invariants, and
  `tests/tooling/test_describe_sync.py` passes.

## Additional context

[`src/wio/init/README.md`](../../../../src/wio/init/README.md) documents the
current `wio.init` guarantees that `promote-docs` will update after delivery.
[`docs/workflow.md`](../../../../docs/workflow.md) documents how this
repository uses its own skills and workflow.
