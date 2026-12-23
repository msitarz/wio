# wio: a configurable, stage-gated workflow engine for AI agents

**Work It Out** (`wio`) compiles one deterministic context bundle for each step
of an agent's work:

- **What is wanted:** the Work's **contract** (plus sections inherited from its
  parents).
- **What this step produces:** the **stage**'s goal, or the skill that holds
  its procedure.
- **How to do it well:** only the project's **rules** for that stage and its
  files.

Between stages, a **gate** hands a small artifact to a fresh agent or a human
before expensive work builds on a wrong premise. Everything lives as plain
files in git, progress is read from `Wio-*` commit trailers rather than status
fields that go stale, and a personal event log pairs session runs with harness
transcripts so you can measure what each stage costs. It fits code, docs,
research, or any git-tracked work, with no server and no vendor lock-in.

## Install and quick start

Requires Python 3.15+ and `git`. Install from GitHub with
[uv](https://docs.astral.sh/uv/):

```sh
uv tool install git+https://github.com/msitarz/wio
```

Or run without installing globally:

```sh
uvx --from git+https://github.com/msitarz/wio wio --help
```

Initialize a git repository and explore offline:

```sh
wio init                  # writes starter .agents/wio/config.toml + 4 starter skills
wio describe --example    # offline reference docs and copyable examples
wio next                  # advises the next action and stage for active Works
```

Pass `--no-skills` to `wio init` for config only, or `--skills-symlink-claude`
to also symlink `.claude/skills/` (automatic under Claude Code).

## Why

When an agent's work goes wrong, it is usually for one of three reasons, and
none of them is a lack of skill:

- **It builds the wrong thing.** The request lived in a chat, and nobody
  confirmed what "done" means. *With wio,* what is wanted is written into a
  contract, and a gate lets a human confirm it before expensive work starts.
- **It drowns in guidance.** Every rule the project has sits in one file, for
  every step, and the rule that matters now is lost among forty that do not.
  *With wio,* each stage sees only the rules for that step and those files.
- **It hands you everything at once.** Your first chance to look is a finished
  800-line diff or report, when changing course costs the most. *With wio,*
  work runs in stages with a gate after each one, so you review a small
  artifact while it is still cheap to change.

### When not to use it

- **You want an agent runtime or autonomous orchestrator.** `wio` is not a
  server, MCP tool, or agent SDK. It compiles context and reads git records;
  your harness or driver runs sessions.
- **Your repo is tiny or throwaway.** If a single `AGENTS.md` already covers
  every task cleanly, `wio` is unnecessary ceremony.
- **You cannot adopt its prerequisites.** `wio` requires Python 3.15+, git
  commit-trailer discipline (`Wio-*`) for progress tracking, and a
  project-owned `.agents/wio/config.toml` (bootstrapped by `wio init`, not a
  pre-baked SDLC).

## How it works

One Work in [wio's own workflow](docs/workflow.md) (one example configuration;
your project chooses its own actions, templates, stages, and rules), from its
contract to a reviewed stage:

**1. Write down what is wanted.** `wio contracts new feature --title "Read
config.toml"` creates a Work: a contract in a directory of its own, started
from the kind's template. A define stage fills it in, and a gate lets a human
confirm it.

**2. Compile the context for a stage.** The agent's first command in a session
names the Work, the action, and the stage:

```text
$ wio context k3m9xq deliver implementation
bundle: 7f3a9c2e

work: k3m9xq (Read config.toml)
action: deliver
stage: implementation
gate: no
session: any
rules: 2
size: 4812 bytes, 96 lines (body)
command: wio context k3m9xq deliver implementation

--- stage ---

Implement the stubbed leaves until the tests and checks pass.

--- contract ---

# Read config.toml
...the contract, with the sections it inherits from its parents...

--- rules ---

Rules for root wio (src, tests, scripts):

contract-upkeep.UPK001 false-assumption-amends-the-contract
When an assumption proves false, stop and ask the driver to amend the contract
through the amend action, instead of working around it in the code.

Why: A workaround hides the changed intent from every reader of the contract,
and the next stage builds on the wrong premise.

contract-upkeep.UPK002 correct-diagrams-to-the-implementation
...

If your context was compacted, run the command in the header again.
```

Same inputs, same bytes: two sessions with the same `bundle` id saw the exact
same context.

**3. Commit with a record.** Every commit of the stage says what it is:

```text
feat(config): read config.toml

Wio-Work: k3m9xq
Wio-Action: deliver
Wio-Pipeline: architecture, architecture-review, implementation, implementation-review, confirm
Wio-Stage: implementation
Wio-Items: AC-1, AC-2
```

**4. Stop at the gate.** `implementation-review` runs in a fresh session with
its own rules, judges the commit against the contract, and records
`Wio-Result: pass` or `fail`. The driver decides what comes next.

| Term | In one line |
| --- | --- |
| **Work** | A Markdown file whose first line opens a `wio` metadata block: its contract. |
| **Template** | What contracts of one kind share: sections, checks, inherited sections and default actions. |
| **Nesting** | A Work is a leaf or a parent; children and inherited sections are computed, never stored. |
| **Action** | A named kind of work on a Work, such as `define` or `deliver`. None are built in. |
| **Stage** | One step: a goal or a skill, the rules it adds to its roots' rules, and a session policy. |
| **Gate** | A stage that judges the previous stage's artifact and records a result. |
| **Stage preset** | A named, ordered list of stages that an action can run. |
| **Rule preset** | A named selection of rules that a root or a stage can name. |
| **Rules** | Atomic do/don't instructions with a reason, grouped into rulesets and selected by roots and stages. |
| **Record** | The `Wio-*` trailers in a commit message that tie it to a Work and a stage. |

An action's pipeline can be as long as a typed flow (typed boundaries, a wired
skeleton, the implementation, with a review after each) or as short as a single
`implement` stage. See [docs/concepts.md](docs/concepts.md) for the engine
model and diagram, [GLOSSARY.md](GLOSSARY.md) for exact terms, and
[docs/workflow.md](docs/workflow.md) for how this repository uses it.

## Harness and agent ergonomics

- **Offline self-documentation:** `wio describe` (and
  `wio describe <subcommand> [--json] [--example]`) ships deterministic
  reference docs and copyable examples with every installed version, so agents
  do not need to read source code or search the web.
- **Built-in harness awareness:** recognizes `antigravity`, `claude-code`, and
  `codex` out of the box (plus custom `[harnesses.<name>]` entries) for
  `wio log` `session`/`parent`/`root` lineage, per-harness `session` and
  `next_metadata` stage hints, and automatic temp-file spill when oversized
  `wio context` or `wio describe` output would overflow a tool cap.
- **Single-pass validation and drift checks:** `wio check` validates config,
  templates, contracts, rules, and `.agents/wio/wio.lock` in one process for
  commit hooks and CI.
- **Incremental adoption:** start with `wio init` (`implement` -> `review`) or
  just `contracts` + `context`, and add `trailers`, `next`, `lock`, templates,
  and extra gates only as the repository needs them.

## Commands

| Command | Purpose |
| --- | --- |
| `wio check` | Validate config, templates, contracts, rules and lockfile |
| `wio config` | Read, show and validate `.agents/wio/config.toml` |
| `wio context` | Compile the contract, the stage's goal or skill, and the rules for a stage |
| `wio contracts` | Create, list, check, show and print skeletons for Work contracts |
| `wio describe` | Describe the engine or one subcommand offline as text or JSON |
| `wio init` | Initialize `.agents/wio/config.toml` and starter skills in a repository |
| `wio lock` | Write or check the workflow lockfile (`.agents/wio/wio.lock`) |
| `wio log` | Record and show context and review events |
| `wio next` | Advise the next action and stage for active Works |
| `wio rules` | Create, check, list and show rule files, also for a given path |
| `wio templates` | List, show, check and explain the templates that contracts follow |
| `wio trailers` | Write, check and fold the records that tie commits to stages |

## Principles

- **The working tree stores contracts; the history stores progress.**
  Contracts have no status fields, because a commit cannot record a fact that
  only becomes true after it lands. Each commit records which stage it works on
  instead.
- **Compute, don't store.** Children, roots of parents, inherited sections,
  and the Work tree are derived.
- **Deterministic context.** A script picks the rules for a stage; nothing
  depends on a model guessing which guidance applies.
- **The driver decides.** Which action and stage is current is a decision by
  the human (or an orchestrator), not a recorded fact. `wio` can propose the
  next step from git records, but it never blocks one.
- **Skills are procedures, rules are atoms, tools are checks.** Guidance with
  steps, references, or scripts is a skill. One instruction with a reason is a
  rule, and a stage loads only the rules its roots and its own selection name.
  Anything a linter or type checker can catch belongs in that tool's config,
  not in a bundle.

## FAQ

### What is progressive intent discovery?

Instead of trying to specify every detail in one giant upfront prompt—or
skipping design and letting an agent guess—intent is narrowed in small,
grounded rounds matched to the repository's maturity:

- **Stage 1 — Genesis:** problem framing, runtime/deployment model, NFRs, and
  system boundaries (deferring implementation details until spikes land).
- **Stage 2 — Scaffolded:** integration seams, module ownership, schema/API
  contracts, and deterministic checks.
- **Stage 3 — Evolution:** behavioral deltas, preserved invariants, backwards
  compatibility, and targeted regression cases.

Each round grounds both driver and agent in the live repo, records guesses as
explicit assumptions, and confirms the contract before delivery begins.

### How do the starter skills work?

`wio init` scaffolds four repo-agnostic skills under `.agents/skills/` to cover
setup, onboarding, measurement, and evolution:

- **[`wio-define-meta`](.agents/skills/wio-define-meta/SKILL.md):** inspects
  your live config, templates, rules, and repo maturity stage, then generates a
  project-specific `wio-define` skill tailored to that stage—including a
  graduation milestone for when to regenerate it.
- **[`wio-guide`](.agents/skills/wio-guide/SKILL.md):** read-only workflow Q&A
  and onboarding grounded strictly in `.agents/wio/` and `wio describe`.
- **[`wio-analyse`](.agents/skills/wio-analyse/SKILL.md):** read-only analysis
  of `wio log`, git `Wio-*` history, and harness transcripts to surface turn,
  token, time, and friction hotspots.
- **[`wio-workflow-tune`](.agents/skills/wio-workflow-tune/SKILL.md):** safely
  evolves config, stages, gates, templates, rules, and hooks (optionally using
  `wio-analyse` telemetry), checks blast radius on active Works, and verifies
  with `wio check` and `wio lock`.

### Why not just put everything in `AGENTS.md` or `CLAUDE.md`?

Static instruction files load every rule on every turn, so contract authoring,
coding, review, and docs rules all compete for attention. `wio` keeps
`AGENTS.md` thin and compiles only the contract, stage goal or skill, and rules
matching that stage and the Work's roots.

### Does `wio` lock me into one AI harness or orchestrator?

No. `wio` is a plain CLI with no server, daemon, or agent SDK dependency. It
includes built-in harness definitions for `antigravity`, `claude-code`, and
`codex` (plus custom `[harnesses.<name>]` entries), while leaving session
execution to you or whatever harness/orchestrator you use.

### Do I need to adopt the full multi-stage workflow on day one?

No. `wio init` starts with a two-stage `deliver` (`implement`, `review`), and
you can adopt `trailers`, `next`, `lock`, custom templates, and extra review
gates incrementally as the project grows using `wio-workflow-tune` and
`wio-define-meta`.

### How do agents learn `wio` without reading the repo or searching the web?

Run `wio describe` or `wio describe <subcommand> [--json] [--example]`. Every
installed version carries its own offline, deterministic documentation and
examples.

### What happens if a contract turns out to be wrong mid-delivery?

Intent changes are not hidden in code workarounds. Workflows can separate an
**amend** action (changing criteria or assumptions and invalidating downstream
delivery stages via `invalidated_by`) from a **ratify** action (aligning
wording or diagrams with what was built without changing guarantees or
triggering rework), as in [wio's own workflow](docs/workflow.md).

### What about major intent or NFR changes that invalidate nested contracts?

Actions like `amend` and `ratify` in [wio's own workflow](docs/workflow.md) are
meant for minor scenario, criterion, or wording adjustments—not foundational
rewrites. When a major change (such as shifting core NFRs or key architectural
assumptions) invalidates work already delivered in nested child contracts, it
is cleaner for the driver to revert the invalidated commits and redefine the
affected contracts under the new NFRs rather than stretching `amend` across a
collapsed foundation.

## Development

You need [uv](https://docs.astral.sh/uv/).

```sh
make install   # sync the environment and install the git hooks
make check     # run every check and the fast tests
```

`make help` lists the other targets.

[AGENTS.md](AGENTS.md) lists commands and conventions for contributors and
agents working in this repo, and [tests/README.md](tests/README.md) describes
the test strategy. Commit messages follow Conventional Commits and are checked
by a hook.

## Read next

- [docs/concepts.md](docs/concepts.md): the engine model, metadata format,
  diagrams, and `Wio-*` record specification.
- [docs/workflow.md](docs/workflow.md): the concrete workflow this repository
  runs on `wio`.
- [GLOSSARY.md](GLOSSARY.md): definitions of project terms.
- `wio describe` / `wio describe <subcommand> --json`: live, version-matched
  CLI reference.

## License

Apache License 2.0. See [LICENSE](LICENSE).
