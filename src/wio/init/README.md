# `wio.init`

`wio.init` implements repository initialization (`wio init`): deterministic
starter config generation ([template.py](template.py), typed in
[template.pyi](template.pyi)), bundled repo-agnostic starter skill loading
([skills.py](skills.py), typed in [skills.pyi](skills.pyi), reading package
data under `skills/`), the non-destructive command handler
([command.py](command.py), typed in [command.pyi](command.pyi)), and the CLI
spec ([`__init__.py`](__init__.py)).

```mermaid
flowchart LR
    CLI["wio.cli.table._init"] --> CMD["InitCommand"]
    REPO["Repository"] --> CMD
    FS["FileSystem (+symlink)"] --> CMD
    ENV["Environment"] --> CMD
    TMPL["minimal_config"] --> CMD
    SKILLS["starter_skills"] --> CMD
    DATA["skills/*/SKILL.md"] --> SKILLS
    HARNESS["resolve_active_harness"] --> CMD
    CMD --> CFG[".agents/wio/config.toml"]
    CMD --> OUTSKILLS[".agents/skills/*/SKILL.md"]
    CMD --> CLAUDELINK[".claude/skills/* symlinks"]
```

## Guarantees

- **Deterministic starter config.** [`minimal_config`](template.pyi) returns
  deterministic UTF-8 TOML with LF line endings, a single trailing newline, and
  no timestamps, declaring `deliver` (`implement`, `review` with `gate = true`
  and `session = "fresh"`) bound through `[works.defaults.actions]` so
  template-less Works can be created and advanced immediately while passing
  `wio config check` with zero diagnostics (covered by
  [unit tests](../../../tests/unit/init/test_init.py) and
  [acceptance tests](../../../tests/acceptance/init/test_init.py)).
- **Bundled repo-agnostic starter skills.** [`starter_skills`](skills.pyi)
  loads only the four repo-agnostic skills offline from package data under
  `skills/` via `importlib.resources.files`, so new repositories can immediately
  explore, analyze, and tune their workflow or generate a stage-tailored
  `wio-define` via `wio-define-meta` without copying files from this repository
  or bundling repo-specific workflow skills; `--no-skills` opts out to
  config-only initialization.
  [Starter-skill parity tests](../../../tests/tooling/test_starter_skills.py)
  keep the bundled payloads byte-identical to `.agents/skills/`, and
  [packaging tests](../../../tests/packaging/test_build.py) verify isolated
  wheel execution and wheel hygiene (no `README.md`, `GLOSSARY.md`, or
  dotfiles).
- **Optional Claude Code skill symlinks.** When skills are enabled and either
  `--skills-symlink-claude` is passed or
  [`resolve_active_harness`](../formats/delivery.pyi) selects `"claude-code"`
  using [`DEFAULT_HARNESSES`](../models/config.py) and empty `prefer_harness`
  (since no config file exists yet), `InitCommand`
  creates relative symlinks via [`FileSystem.symlink`](../io/ports.pyi)
  pointing to `../../.agents/skills/<name>` while preserving unrelated
  `.claude/skills/` entries. Reusing shared built-in harness resolution
  (including `WIO_PREFER_HARNESS` precedence) avoids duplicating `CLAUDECODE`
  environment checks, and relative targets keep `.claude/skills/` portable
  across clones and worktrees.
- **Non-destructive preconditions.** `InitCommand` ([command.pyi](command.pyi))
  turns `Repository.root()`'s `RuntimeError` outside a git repository into
  `WioError` (exit `2`, empty stdout, neither `.agents/` nor `.claude/` created)
  and checks every planned target and non-directory or symlink parent path
  before writing anything, failing with exit `2` and leaving existing regular
  files, directories, and valid or broken symlinks untouched; when Claude
  symlinking is disabled, `.claude/` conflicts do not block initialization.
- **CLI surface and offline sync.** [`InitSpec`](__init__.py) registers
  mutually exclusive `--no-skills` and `--skills-symlink-claude` options, has no
  `--json` flag, and rejects unsupported flags (`--migrate`, `--force`,
  `--json`) with exit `2`; [`wio.cli.table`](../cli/table.py) wires
  `InitCommand` lazily with `Environment` and
  [`wio.describe.registry`](../describe/registry.py) keeps `init` synchronized
  offline ([describe sync tests](../../../tests/tooling/test_describe_sync.py)).
- **Architecture boundary.** `wio.init` follows the
  [component dependency direction](../README.md#dependency-direction) enforced
  by [`tach.toml`](../../../tach.toml), imports no sibling components, reuses
  `resolve_active_harness` from `wio.formats`, and reaches the repository,
  filesystem, and environment solely through `wio.io.ports` and
  `wio.env.ports`.
