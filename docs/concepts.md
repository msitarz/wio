# wio core concepts

This document explains the engine of wio: the few concepts everything else is
built from. It does not describe a particular process: the process this
repository runs on the engine, with its actions, stage presets and gates, is
[wio's own workflow](workflow.md), and names from it appear here only as
examples. Terms are defined in the [glossary](../GLOSSARY.md). Open points are
listed under [Open points](#15-open-points).

## 1. What the engine does

wio reads Markdown files that carry a small metadata block, and compiles each
of them, for one step of work, into the context an agent session reads first.
That is the whole engine:

1. **Read.** A **Work** is a Markdown file under the Works directory, its
   **contract**, whose first line opens a `wio` metadata block
   ([Which files are Works](#which-files-are-works)). The block names the
   Work's **template**, if it follows one, its roots, its dependencies and its
   own actions. wio reads the rest of the file only by its headings.
2. **Check.** wio checks each contract: the metadata, and the sections that
   its directives require, from its template or, without one, from its own
   headings.
3. **Compile.** Given a Work, an **action** and a **stage**, `wio context`
   prints a bundle: the stage's goal, skill pointer or human confirmation
   guidance, the contract with the inheritable sections of its ancestors, and
   the **rules** selected for the stage.
4. **Record.** Every commit of a stage carries a **record** in its message,
   and wio reads progress from those records, never from the files.

What a contract says, which stages exist and what they produce are the
workflow's: its templates, its config and its rulesets. In
[wio's own workflow](workflow.md#2-what-a-contract-states), a contract states
one outcome and the behaviors that show it was achieved, but the engine never
relies on that.

The engine exists because an AI agent produces better work when three things
are true, and each concept serves one of them:

1. It knows what is wanted, and a human has confirmed that before expensive
   work starts.
2. At each step it sees only the guidance that applies to that step, not every
   rule the project has.
3. A human or a fresh reviewer can stop the work at a chosen point and look at a
   small artifact, not at a finished 800-line diff.

| Need | Concept |
| --- | --- |
| Know what is wanted | **Work contract** |
| Give contracts of one kind the same shape, checks and defaults | **Template** |
| Break big work into small pieces | **Nesting** (parent and leaf Works) |
| Name the kinds of work done on a Work | **Action**, declared by the project |
| Do an action in separate steps | **Stage** |
| Stop and decide between steps | **Gate** |
| Give each step only its own guidance | **Rules**, selected by roots and stages and compiled into context |

In one sentence: wio runs **actions** on a **Work**. An action's pipeline is a
**stage preset** or a list of stages, some of them gates. A **template** gives a
contract its shape and its default actions, rules are selected for every stage,
and every commit of a stage carries a **record** in the git history. Everything
else (skills, stage presets, rule presets, rulesets, the event log) plugs into
these.

The engine prepares and describes the work; it does not move it forward. That is
the job of a **driver**: whoever advances a Work through its stages, whether a
human or an orchestrator. The driver names the action and the stage, honors the
gates and decides what happens after a back-edge. The engine never decides
these things itself. It can propose the next step, and it warns about
inconsistencies, but it never blocks a choice.

```mermaid
flowchart LR
    T[Template] -->|shapes| C[Work contract]
    T -->|default actions| A[Action]
    C -->|may replace| A
    A --> S[Stage]
    S --> G[Gate]
    G -->|pass| S2[Next stage]
    G -->|gap found| S
    G -->|contract wrong| C
    S -->|record| H[Git history]
    R[Rules] -->|selected by roots and stages| X[wio context]
    C --> X
    S --> X
    X --> AG[Agent session]
```

## 2. What wio reads

wio reads a small set of names and markers in a project's files, and nothing
else in them. This section lists them by the file they appear in, each with its
presence, its purpose and the section that defines it. Presence is *required*,
*optional* or *reserved* where the design says so, and *open* where it does
not say yet; elsewhere, too, *open* marks a form that is not settled
([Open points](#15-open-points)). A dash means presence does not apply.

### A Work contract

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `<!-- wio ... -->` or `+++` | *required* | The metadata block, on the file's first line, that makes a marked file a Work. | [Which files are Works](#which-files-are-works), [Metadata forms](#metadata-forms) |
| `wio` | *required* in `+++` | The marker, `wio = 1`: the version of the metadata format. | [Metadata forms](#metadata-forms) |
| `id` | *required* | The Work's short random id, which dependencies, records and the event log key on. | [Identity and location](#identity-and-location) |
| `template` | *optional* | The template the contract follows, which gives its sections, checks and default actions; without one, the contract takes its actions from the config's defaults and its directives from its own headings. | [Anatomy](#anatomy), [Without a template](#without-a-template) |
| `roots` | *optional* | The roots the Work touches, which select its rules. | [Roots of a Work](#roots-of-a-work) |
| `depends_on` | *optional* | The Works this one waits for. | [Dependencies](#dependencies) |
| `[actions]` | *optional* | The actions whose pipelines the Work replaces. | [Where the pipeline comes from](#where-the-pipeline-comes-from) |
| `[x]` | *optional* | The one table for the project's own data: wio skips its contents, while any other unknown key of a contract gets a warning. | [Anatomy](#anatomy) |
| `tracks` | *reserved* | Planned: which items of other Works an item contributes to. | [Tracking items](#tracking-items-planned) |
| First heading | *optional* | The Work's title. | [Anatomy](#anatomy) |
| `##` headings | — | The sections checked against their directives, from the template or, without one, from the contract's own headings, and the ones a descendant inherits. | [Checking a contract](#checking-a-contract-against-its-template) |
| Directory layout | — | Under `nesting`, a Work's parent is the Work of the nearest directory above that holds exactly one; under `flat`, no Work has a parent. | [Parent and leaf](#parent-and-leaf) |

### A template

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `kind` | *required* | The declared kind the template serves. | [Kinds and entry templates](#kinds-and-entry-templates) |
| `description` | *optional* | What tools show when they list templates. | [What a template is](#what-a-template-is) |
| `shape` | *optional* | A free description of the Work the author expected, such as `"leaf"` or `"parent"`. | [What a template is](#what-a-template-is) |
| `[actions]` | *optional* | The default pipeline of each action. | [Where the pipeline comes from](#where-the-pipeline-comes-from) |
| `[contract]` | *optional* | The metadata of the contracts the template produces. | [From template to contract](#from-template-to-contract) |
| `<!-- wio: required -->` | *optional* | The section must be present in the contract. | [Directives](#directives) |
| `<!-- wio: items>=N -->` | *optional* | The section must hold at least `N` items. | [Directives](#directives), [Item ids](#item-ids) |
| `<!-- wio: pattern=... -->` | *optional* | The section's items must match a regular expression, and the matches are their item ids; it is written plainly or between double quotes. | [Directives](#directives), [Item ids](#item-ids) |
| `<!-- wio: inherit -->` | *optional* | The section is included in every descendant's resolved view. | [Inheritance, computed](#inheritance-computed) |

### A rule file

A rule file is a Markdown file whose metadata block, in either form, the
comment `<!-- wio ... -->` or `+++` front matter, holds these keys. Its file
name carries no meaning, and the rule may be at any depth of its ruleset.

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `code` | *required* | The rule's identifier, whose letters are its family. | [Codes and families](#codes-and-families) |
| `name` | *required* | The rule's name, lower-case words joined by hyphens, shown with its code. | [Codes and families](#codes-and-families) |
| `description` | *optional* | One line that says what the rule is for, shown with it by `wio rules list` and `wio rules show`; it is not the summary, which is cut from the body. | [What a rule is](#what-a-rule-is) |
| Body | — | The text a bundle shows as written: instruction, `Why:` and `Example:`. | [What a rule is](#what-a-rule-is) |

### A ruleset's `ruleset.toml`

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `description` | *optional* | What the ruleset is for. | [Rulesets on disk](#rulesets-on-disk) |
| `[families]` | *optional* | The code prefixes the ruleset owns, with their topics. | [Codes and families](#codes-and-families) |
| `[rule_presets.<name>]` | *optional* | The ruleset's rule presets, with `rules_include` and `rules_exclude` naming its own items by bare name. | [Rule presets](#rule-presets) |

### The config

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `[gates] results` | *optional* | The results a gate can record; `pass`, `fail` and `unknown` by default. | [The event log](#the-event-log) |
| `[works] dir` | *optional* | The Works directory, relative to the repository root; `.agents/wio/works` by default. | [Which files are Works](#which-files-are-works) |
| `[works] hierarchy` | *optional* | The hierarchy mode, `"flat"` or `"nesting"`; `"flat"` by default. | [Parent and leaf](#parent-and-leaf) |
| `[works.defaults.actions]` | *optional* | The default actions of a contract without a template. | [Where the pipeline comes from](#where-the-pipeline-comes-from) |
| `[templates] dir` | *optional* | The templates directory, relative to the repository root; `.agents/wio/templates` by default. | [Kinds and entry templates](#kinds-and-entry-templates) |
| `[templates.kinds]` | *optional* | The valid kinds, each with its entry template. | [Kinds and entry templates](#kinds-and-entry-templates) |
| `[actions.<name>]` | *optional* | An action, with its `description`, `after`, `invalidated_by`, `on_demand`, `completion_ref`, `prolog` and `epilog`. | [What an action is](#what-an-action-is), [What `wio next` proposes](#what-wio-next-proposes) |
| `[roots.<name>]` | *optional* | A root: its `paths`, and its `rule_presets` (*optional*), which select its rules. | [Roots and rulesets](#9-roots-and-rulesets) |
| `[stages.<name>]` | *optional* | A stage: non-human stages require exactly one of `goal` and `skill`; `judge = "human"` gates set neither `goal`, `skill`, nor `session = "fresh"`; `rules_include`, `rules_exclude`, `roots`, `gate`, `judge`, `session`, `next_metadata` and `harnesses` are optional. | [Stage](#7-stage) |
| `[stage_presets]` | *optional* | Named, ordered lists of stages. | [Stage presets](#13-stage-presets-process-built-on-the-engine) |
| `[rule_presets.<name>]` | *optional* | Named selections of rules, with `rules_include` and `rules_exclude`. | [Rule presets](#rule-presets) |
| `[rulesets.<name>]` | *optional* | A ruleset's `alias` (*optional*, at most one) and `root_independent` (*optional*, `false` by default). | [Rulesets on disk](#rulesets-on-disk) |
| `rules_always_include` | *optional* | Rules every stage gets, over any root's or stage's exclude. | [How a rule is selected](#how-a-rule-is-selected) |
| `rules_always_exclude` | *optional* | Codes and families no stage gets: the final veto. | [How a rule is selected](#how-a-rule-is-selected) |
| `[skills] paths` | *optional* | Where wio looks for skills first. | [Stage](#7-stage) |
| `[trailers] reader` | *optional* | How records are read from messages: `scan` or `git`. | [Reading records](#reading-records) |
| `[harnesses.<name>]` | *optional* | Harness session, parent, and root environment-variable definitions, merging with built-in defaults. | [Harnesses](../src/wio/config/README.md#harnesses) |
| `prefer_harness` | *optional* | Harness names in preference order for nested runs. | [Harnesses](../src/wio/config/README.md#harnesses) |
| `[log]` | *optional* | Additional environment variables (`record_env_vars`) for the event log. | [Log settings](../src/wio/config/README.md#log-settings) |
| `[bundle]` | *optional* | `separator` between rules-section items (`\n\n` by default), `size_threshold` in UTF-8 bytes, and per-harness overrides under `[bundle.harnesses.<name>]`. | [The context compiler](#11-the-context-compiler) |

`wio config` shows these settings with their source (`list` and `show`), and
`wio config check` prints every diagnostic of the file, one
`<severity>: <where>: <message>` line each, which every `check` command shares,
including a `[gates] results` that is empty or repeats a result. An error makes
every other command refuse the config. Bare `wio config` prints the help.

### Special values

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `@descendants` | — | In `roots`, the union of the descendants' roots. | [Roots of a Work](#roots-of-a-work) |
| `<ruleset>.<item>` | — | In `rules_*` and `rule_presets`, a family, code or preset of a ruleset, by name or alias. | [Names and references](#names-and-references) |
| `all` | — | After `<ruleset>.`, the preset that holds the whole ruleset. | [Rule presets](#rule-presets) |
| `@work` | — | In a stage's `roots`, the Work's roots. | [Which roots a stage selects](#which-roots-a-stage-selects) |
| `@descendants:<action>` | — | In `after` and `invalidated_by`, that action on any descendant. | [What `wio next` proposes](#what-wio-next-proposes) |
| `@dependencies:<action>` | — | In `after` and `invalidated_by`, that action on the Works in `depends_on`. | [What `wio next` proposes](#what-wio-next-proposes) |

### Commit messages

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `Wio-Work` | *required* | The Works a commit is work on, or `none`. | [Records](#records) |
| `Wio-Action`, `Wio-Stage` | *required* unless `Wio-Work: none` | The action and stage the commit is work on. | [Records](#records) |
| `Wio-Pipeline` | *required* at commit time when the Work declares the action; *optional* in post-hoc checks | The action's resolved stage pipeline, emitted automatically. | [Records](#records) |
| `Wio-Items` | *optional* | The item ids the commit addresses, of the Work's own sections. | [Records](#records) |
| `Wio-Result` | *required* on a gate, absent elsewhere | The gate's result. | [Records](#records) |
| `Wio-Judge` | *optional*, on a gate | Who judged the gate; without it, a human did. | [Records](#records) |
| `Merge`, `Revert`, `Reapply`, `fixup!`, `squash!` | — | Subjects of commits that need no record. | [Records](#records) |
| `This reverts commit <sha>.` | — | Takes the records of the reverted commit back. | [Records](#records) |

### Environment and paths

| Symbol | Presence | Purpose | See |
| --- | --- | --- | --- |
| `$WIO_HOME` | *optional* | The Wio home, where the event log lives; `~/.agents/wio` by default. | [The Wio home](#the-wio-home) |
| `$WIO_AUTO` | *optional* | Enables human-gate bypass in `wio next` and `wio context` (`1`, `true`, `yes`, `on`; empty, `0`, `false`, `no`, `off` disables). | [Gate](#8-gate) |
| `$WIO_PREFER_HARNESS` | *optional* | Comma-separated harness preference order overriding top-level `prefer_harness`, or `none` to clear it. | [Sessions](#sessions) |
| `$WIO_LOG` | *optional* | Set to `off` to disable writing to the event log. | [The event log](#the-event-log) |
| `$TMPDIR` | — | Where a bundle or `wio describe` output is written when delivered to a default temporary file. | [The context compiler](#11-the-context-compiler) |
| `.agents/wio/config.toml` | — | The config. | [Glossary](../GLOSSARY.md) |
| `.agents/wio/wio.lock` | — | Optional workflow lockfile checked by `wio lock check`, `wio check` and `wio context`. | [The workflow lockfile](#the-workflow-lockfile) |
| Works directory | — | Where wio looks for Works: `[works] dir`, `.agents/wio/works` by default. | [Which files are Works](#which-files-are-works) |
| Templates directory | — | The templates: `[templates] dir`, `.agents/wio/templates` by default; a file without a `wio` block is ignored. | [Kinds and entry templates](#kinds-and-entry-templates) |
| `.agents/wio/rules/` | — | The repository's rulesets, one directory each. | [Rulesets on disk](#rulesets-on-disk) |
| `<dir>/<skill>/SKILL.md` | — | A skill a stage names, in the skill paths or a harness's skill directories. | [Stage](#7-stage) |

## 3. Work contract

### What it is

A Work contract is a Markdown file under the Works directory that starts with
a metadata block that wio reads, followed by a Markdown body that agents and
people read. wio uses the metadata to find the Work's roots, dependencies and
actions, and puts the body into bundles as written.

Any marked file can be a contract, whatever its name and the directories above
it ([Which files are Works](#which-files-are-works)), so a project can mark the
spec files it already has instead of moving them.

A contract's directory can keep everything about its Work in one place. A
workflow can store the artifacts of its own process next to the contract:
notes, an investigation's findings, an evaluation's results. These are not
source code. They stay with the Work, and reach the code only if a stage
carries them there. wio ignores every file that is not marked and does not put
it into bundles, so a stage that needs one reads it itself.

A contract may also name a **template**
([Templates and kinds](#4-templates-and-kinds)). Contracts of one kind share a
template, which gives them their sections, the checks those sections must pass
and their default actions. A contract without one stands on its own
([Without a template](#without-a-template)). This section describes the
contract on its own, and [Templates and kinds](#4-templates-and-kinds) adds
what a template supplies.

A bundle shows each contract, and each section it inherits, without its
metadata block, in either of the forms that
[Metadata forms](#metadata-forms) states, and without the directive comments
at the end of its headings, because both are for wio. Every other HTML comment
stays in the bundle as written. The Work's id still reaches the agent, because
the bundle's header names the Work and the command that produced the bundle
([The context compiler](#11-the-context-compiler)).

A contract holds no progress: wio writes none into it and reads none from it.
The reason is mechanical. Progress changes with every stage. If it lived in the
file, every stage would edit the same lines and the file would turn into a
conflict magnet. Progress lives in the history instead ([Records](#records)).
The contract changes only when someone decides to change what it says.

### Anatomy

A contract has a small block of metadata for wio and Markdown sections for
people and agents.

The metadata is TOML. It sits inside an HTML comment that opens on the file's
first line, so it is hidden when the contract is rendered and readable in the
source:

```markdown
<!-- wio
id = "k3m9xq"
template = "feature.leaf"
roots = ["api"]
depends_on = ["a7b2c4"]

[actions]
deliver = ["implementation"]
-->

# Short title
```

- `id`: a short random id.
- `template`: the name of the template this contract follows
  ([What a template is](#what-a-template-is)). Optional: a contract without
  one stands on its own ([Without a template](#without-a-template)). A contract
  that names a template that does not exist is an error.
- `roots`: the names of the roots the Work touches (see
  [Roots of a Work](#roots-of-a-work)). It may be empty, for example while a
  Work is still being defined.
- `depends_on`: an optional array of Work ids that this Work waits for (see
  [Dependencies](#dependencies)).
- `[actions]`: optional. The pipelines of the Work's actions, where it differs
  from its template's defaults or, without a template, from the config's
  defaults (see
  [Where the pipeline comes from](#where-the-pipeline-comes-from)).

TOML comments in metadata are not carried when wio prepares or rewrites a
block; explanations for the agent belong in the Markdown body of the template.
Its authoring comments are kept in the contract.

wio knows these keys, and an unknown key is a **warning** in contracts and
rules, naming the key and the known key it is close to, if any (for example,
"unknown key `depend_on` in the metadata. Did you mean `depends_on`?"). A typo
is visible and nothing is blocked. The config and templates are stricter: a key
they do not know is an error, because every command or contract built from them
reads it. A known key with a wrong type, such as a string where a list belongs,
is an error. Keys planned for later, such as `tracks` for tracking items, are
reserved and do not warn. Data of a project's own goes in a table named exactly
`[x]`. wio skips whatever it holds and never warns about it, while a table of
any other unknown name warns like any unknown key:

```toml
[x]
ticket = "PAY-142"
```

The title is the first heading and is stored nowhere else. There is no `parent`
field, because the hierarchy mode derives the hierarchy from the directory
layout (see [Parent and leaf](#parent-and-leaf)).

The body is prose. wio reads its first heading as the title and its `##`
headings, which are
[checked against the template](#checking-a-contract-against-its-template); the
rest it passes into bundles as written.

Why prose and not a strict schema? Because the reader is mostly an agent, and an
agent reads prose well. wio only needs the metadata and a few headings, so only
those are machine-checked.

### Metadata forms

wio also reads the same TOML as front matter between `+++` lines. A template
picks the form, and contracts made from it use the same form. The templates in
this repository use the comment form because GitHub shows `+++` front matter as
plain text, while other forges, GitLab for example, render it. A setting for the
form, and a command that rewrites it, may come later.

Both forms start on the file's first line. The **marker** `wio = 1` names the
version of the metadata format, so a later format can be told apart:

- In `+++` front matter the marker is required, because those delimiters are
  not specific to wio: front matter without it is silently not a Work.
- In the comment form the marker is optional, because `<!-- wio` already marks
  the file and implies version 1. A marker given there is checked.
- A marker with a version wio does not know, such as `2`, or of the wrong type,
  such as `true` or `"1"`, is an error that names the versions wio knows: the
  file claims to be a Work that wio cannot read.
- A `<!-- wio` block that does not close, or whose TOML does not parse, is an
  error that names the file. `+++` front matter that does not close or parse
  is the same error when its text contains `wio =`, and is otherwise silently
  not a Work, because wio cannot tell it from another tool's.

A forgotten marker still shows: a `depends_on` that names the Work's id is an
unknown id, and the Work is missing from the list of Works.

TOML was chosen over YAML, for now, for simplicity: it needs only the standard
library for reading, and strings are always quoted, so an id such as `234567` is
never read as a number. The choice is cheap to change: add a YAML reader and
writer (using a safe load) and change the templates.

### Which files are Works

A Work is a **marked file**: a file under the Works directory whose name ends
in `.md`, matched case-sensitively so that the same files are Works on every
file system, and whose metadata block starts on its first line
([Metadata forms](#metadata-forms)). The comment form opens with `<!-- wio`
followed by whitespace or the end of the line, and `+++` front matter holds
the marker. A leading UTF-8 byte-order mark is skipped. A block that
starts on any later line, after a blank line too, does not make the file a
Work, so a document that quotes `<!-- wio` is not one. The file's name and the
directories above it play no part.

- The **Works directory** is `[works] dir`, a path relative to the repository
  root whose default is `.agents/wio/works`. A path that is not a normalized
  path inside the repository is an error, as for root paths. A Works directory
  that does not exist holds no Works when it is the default, and is an error
  when `[works] dir` names it; one that is not a directory, or is a symbolic
  link, is an error.
- wio walks the Works directory recursively and reads every `.md` file in it.
  Below the Works directory it skips directories whose names start with `.`,
  so that tool directories such as `.git` and hidden scratch directories are
  never read, and it follows no symbolic link, to a directory or to a file, so
  every Work has exactly one path.
- A `.md` file that cannot be read or decoded as UTF-8 is an error that names
  the file.
- wio reads the working tree, so a Work that is not committed yet is found, and
  it consults neither `.gitignore` nor a glob setting. The marker already rules
  out other tools' files, and a glob can be added later without breaking
  anything.

`wio contracts show`, given a file that is not a Work, fails and names why. It
gives at least these reasons, whose exact wording is provisional:

- the path does not exist, or is not a file;
- the name does not end in `.md`;
- the file has no metadata block, or its block does not start on the first
  line;
- its `+++` front matter has no readable marker;
- the path is outside the Works directory, or under a directory below it whose
  name starts with `.`;
- the path is, or runs through, a symbolic link.

An unreadable `<!-- wio` block, or unreadable front matter that contains
`wio =`, is not among these reasons: it is the error that
[Metadata forms](#metadata-forms) states.

### Example: adopting wio in a flat folder of specs

A project already keeps its specs as dated files in one folder, as superpowers
does, and wants wio to run its actions on them without moving, renaming or
templating them:

```text
docs/superpowers/specs/
  2026-11-02-login-design.md
  2026-11-04-export-design.md
```

Each file gains a `+++` block on its first line, with the marker and a
generated id, and keeps the rest of its text as it was. Ids are generated, not
made up ([Identity and location](#identity-and-location)); until a command such
as `wio contracts adopt` writes the block ([Open points](#15-open-points)), a
person or a script adds it:

```markdown
+++
wio = 1
id = "q7w2ke"
+++

# Login design
```

The other file gets a block of its own, with its own id.

Its config already declares a `deliver` action and an `implementation` stage
that names its own `roots`, such as `roots = []`, so the stage does not select
the Works' roots, which these Works do not have
([Which roots a stage selects](#which-roots-a-stage-selects)). Next to them the
project adds two settings, and nothing else:

```toml
[works]
dir = "docs/superpowers/specs"

[works.defaults.actions]
deliver = ["implementation"]
```

wio then finds two Works, one per marked file
([Which files are Works](#which-files-are-works)). The config sets no
`hierarchy`, so the mode is `flat` and neither Work has a parent
([Parent and leaf](#parent-and-leaf)). Neither names a template, so each takes
its title from its first heading, has its sections checked only by the
directives it carries, here none, and has one action, `deliver`, whose pipeline
comes from the config defaults, as `wio contracts show` says
([Without a template](#without-a-template),
[Where the pipeline comes from](#where-the-pipeline-comes-from)). No step
needs a template, a kinds table, a moved or renamed file, or a directory per
spec.

### Identity and location

- The `id` that wio generates is random and short: 6 characters of lowercase
  Crockford base32. An id that a person writes may have any other form that a
  record can carry: it is not empty, holds no whitespace or comma, and is not
  `none` ([Invariants wio checks](#invariants-wio-checks)).
  It is generated, not written by a model, because models invent or duplicate
  ids. It is not a UUID (too long, untypeable) and not a ticket key (that would
  tie wio to one tracker).
- Two contracts with the same id are an error, and `wio contracts check` names
  both paths. Copying a Work's directory is the usual cause. Ids are what
  dependencies, records and the event log key on, so a duplicate would merge the
  progress of two Works.
- Humans navigate by path and scripts key on the id.
- Any file that is not marked (notes, diagrams, stage artifacts) is ignored.
  Which Works are children of which is the hierarchy mode's
  ([Parent and leaf](#parent-and-leaf)).
- `wio contracts new` writes `<slug>/README.md` in either hierarchy mode,
  because the directory gives the Work's artifacts a home and forges render a
  `README.md`. It creates the Work in the Works directory, or, under
  `nesting`, inside a parent given by id with `--parent`; under `flat`,
  `--parent` is an error. The directory is named by `--slug`, or by a slug
  derived from `--title`, and an existing directory of that name is an error,
  so a Work is never overwritten. A Work that a person writes or moves may have
  any name; only the default of `new` uses `README.md`.
- `wio contracts new --path <path>` writes the Work at that path instead, so
  an agent can follow the workflow's convention, such as `spec.md` in a
  directory of its own or a dated file in a flat folder. The path is relative
  to the repository root, and an absolute path or one that contains `..` is an
  error. It must name a file that would be a Work
  ([Which files are Works](#which-files-are-works)), and one that exists
  already is an error. `new` creates the directories the path needs.
  `--path` excludes `--slug`; under `nesting` the path decides the parent, so
  it also excludes `--parent`, and a path in a directory that already holds a
  marked file, or directly in the Works directory, is an error.

`wio contracts new` may be given no kind. `new <kind>` starts the Work from
the kind's entry template and `new --template <name>` from another template;
given neither, it writes a **bare contract** in the comment form, holding only
the generated `id` and a first heading for the title:

```markdown
<!-- wio
id = "k3m9xq"
-->

# Title
```

`new <kind>` when no kinds are declared is an error that says no kinds are
declared. `--slug`, `--title` and `--root` work as for any Work, and
`--parent` follows the hierarchy mode
([Identity and location](#identity-and-location)).

Creation starts from the template's skeleton. It adds the `id`, applies the
requested roots and title, and leaves the rest of the body, including its
authoring comments, as the skeleton has it. The metadata block is written from
its TOML values: its comments, spacing and inline-table syntax are not carried.
The `id` comes first, after `wio = 1` in front matter. The block uses the
template's first line ending; the body's existing endings, even mixed ones, and
the skeleton's final line endings are kept. Added line endings use the first
line ending, or LF when there is none. A value containing `-->` in a comment
block is escaped so it cannot close the block early.

The command checks its inputs before writing and reports the new id and path
only after the write succeeds. The
[creation implementation](../src/wio/contracts/creation.py) and its
[acceptance scenarios](../tests/acceptance/contracts/test_new.py) give the
options, errors and report forms.

### Changing a contract

wio has no notion of a kind of change. A contract is a file: it is edited, or
its Work's directory is deleted, in a commit like any other, and the commit
carries a record of whichever action the driver ran. The rest follows from
mechanisms described where they belong: which actions become stale is their
`invalidated_by` ([What `wio next` proposes](#what-wio-next-proposes)), a
dependency on a deleted Work is reported by `wio contracts check`
([Dependencies](#dependencies)), and the deleting commit's record is checked
against `HEAD` ([Records](#records)).

Which changes a workflow tells apart, and through which actions, is the
workflow's business. [wio's own workflow](workflow.md#5-changing-a-contract)
tells amending, ratifying and abandoning apart, and
[retires](workflow.md#retiring-a-contract) a contract once it is spent.

## 4. Templates and kinds

### What a template is

A template is a markdown file that contracts of one kind follow. A contract
that names it in `template` takes the rest of what it means to wio from the
template. Only the starting metadata is copied; everything else
is read from the template whenever wio reads the contract, so a change to the
template reaches every contract that follows it:

| The template supplies | How |
| --- | --- |
| The starting metadata, such as `roots`, `depends_on` and `[x]` | Copied once, when `wio contracts new` creates the contract |
| The starting body: headings and authoring comments | Copied once, the same way |
| The default actions | Read live; a contract's own `[actions]` replace them per action |
| The kind | Read live |
| The directives: the checks on its sections, item ids and inheritance | Read live; a directive comment in a contract that follows a template is ignored, with a warning |
| The expected `shape`, leaf or parent | Read live, and not compared with the tree |

On disk, a template holds instructional comments, directives and a metadata
block. Its metadata describes the template itself and what the contracts made
from it look like:

```markdown
<!-- wio
kind = "feature"
description = "A capability delivered directly as one coherent outcome."

[actions]
deliver = "typed-boundary"

[contract]
roots = []
depends_on = []
-->
```

- A template has no `name` key: its **template name** is its file's name
  without `.md`, which a contract's `template` key, `[templates.kinds]` and
  `wio templates show` refer to, so a name cannot differ from where the template
  lives. Two templates cannot share a name.
- `kind` is the template's kind, one of the kinds the config declares.
- `description` is what tools show when they list templates.
- `shape` is optional: a free description, such as `"leaf"` or `"parent"`, of
  the Work the template is for. wio does not compare it with the tree:
  the two disagree for a moment during every split. wio still has no levels:
  the tree decides what a Work is, and `shape` only states what the template's
  author expected.
- `[actions]` holds the default actions of every contract that follows the
  template (see
  [Where the pipeline comes from](#where-the-pipeline-comes-from)).
- `[contract]` is the metadata of the contracts the template produces.

### Without a template

A contract need not name a template, so a project can run wio on its specs
without writing one. What a template would supply then comes from elsewhere:

| A template supplies | A contract without one takes |
| --- | --- |
| The starting metadata and body | The bare contract that `wio contracts new` writes ([Identity and location](#identity-and-location)) |
| The default actions | `[works.defaults.actions]` in the config ([Where the pipeline comes from](#where-the-pipeline-comes-from)) |
| The kind | None |
| The directives | Its own `##` headings ([Directives](#directives)) |
| The expected `shape` | None, and `shape` is not compared with the tree anyway |

It gets the metadata checks of every contract, and takes its title from its
first heading. Its `##` headings are checked only by its own directives, so it
can loosen its own checks by editing them; a project that wants checks a
contract cannot escape writes a template.

### From template to contract

When wio creates a contract from a template, it prepares the template as a
contract skeleton. The `[contract]` table is promoted to the top level
(`[contract.foo]` becomes `[foo]`), and the template's own keys (`kind`,
`shape`, `description` and `[actions]`) are dropped. wio always sets `id` and
`template` itself, even if the template specifies them, and it removes comments
from the metadata, because they belong to the template author. The template's
own keys have no `name` among them: a template is named by its file. So a
template can, for example, give every contract a ticket key to fill in:

```toml
[contract.x]
ticket = ""      # in the template; the contract gets [x] ticket = ""
```

A contract created from a template therefore has exactly the shape the template
describes, and the agent that fills it in sees that shape.
`wio templates show <name>` prints that prepared skeleton without creating a
Work, so a skill can name a template and show it to the agent without knowing
which file holds it. It prints the bare skeleton, with nothing around it on
standard output and nothing on standard error, and the output is the same on
every run. That skeleton has the `template` key and no `id`, whereas
`wio contracts new` adds the `id` when it writes the contract: pasted as it is,
the skeleton fails `wio contracts check`. The name is the template's name, with
its case, and a name that no template has is an error that lists the names that
exist. A project with a template error is refused, as `wio templates list`
refuses it.

Carrying an existing Work's identity into a skeleton belongs to
`wio contracts skeleton`, and `--work` and `--keep` are not options of
`wio templates show`. With `--work <id>`, `wio contracts skeleton <name>`
prepares the skeleton for that existing Work: `template` is the requested
template, and the Work's `id` and `depends_on` are carried over, because they
are its identity and its ordering in any template. Everything else comes from
the new template's defaults. `--keep <key>`, which can be repeated, carries
more on request: it takes any key or table of the Work, so `--keep roots` and
`--keep actions` keep its roots and its action overrides, and `--keep x` keeps
data of its own, which a move between templates would otherwise lose. The keys
that the skeleton handles already, `id`, `template`, `depends_on` and `wio`,
cannot be kept. wio knows no procedure for moving between templates, so it never
decides what else to keep: the skill that knows its templates does. On standard
error, wio lists the Work's metadata the skeleton does not carry, so nothing is
dropped silently; standard output stays the skeleton. A stage that moves a Work
to another template uses `wio contracts skeleton` with `--work`, so the Work
keeps its id and its records.

### Kinds and entry templates

The templates and their kinds live in one optional `[templates]` table, so a
project without templates leaves it out:

- `[templates] dir` is the templates directory, a path relative to the
  repository root whose default is `.agents/wio/templates`; a path that is not a
  normalized path inside the repository is an error. A missing default directory
  holds no templates; a `[templates] dir` that is set and missing, that is not a
  directory or that is a symbolic link is an error.
- wio walks that directory as it walks the Works directory
  ([Which files are Works](#which-files-are-works)): names end in `.md`,
  matched case-sensitively; directories below it whose names start with `.`
  are skipped; no symbolic link is followed; and a file that cannot be read or
  decoded as UTF-8 is an error that names it. A file there is a template when
  its `<!-- wio` block, or `+++` front matter with the marker, starts on its
  first line, after a byte-order mark if there is one; any other file is
  ignored. A template is named by its file.
- Finding the templates reports what it cannot read, a `kind` that is missing or
  not a string, a `shape` or `description` that is not a string, and two files
  with one name as error diagnostics that name their place, which the other
  commands that read a template can use. `wio templates list` refuses to list
  while there is one, and `wio templates check` shows them all.
- `[templates.kinds]` declares the valid kinds, and for each kind its **entry
  template**: the template that new Works of that kind start from. It sits
  under `[templates]` because a kind exists only to choose an entry template.

```toml
[templates.kinds]
feature = "feature.draft"
bugfix = "bugfix"
```

A template keeps a required `kind`, and its `shape` stays in its metadata. A
`[kinds]` table at the top level of the config is an unknown key, which
`wio config check` reports as an error, as it does for any key the schema does
not know, in any table.

A kind groups templates that serve one sort of Work. A kind can have any
number of templates (a draft, a leaf, a parent, or seven others), each with its
own actions. wio gives them no level or shape: which template a contract follows
is the contract's `template` field, and that decides its sections and its
actions. `wio contracts new feature` creates a Work from `feature.draft`, and a
template can also be chosen by name.

How a Work moves from its entry template to another one, for example from a
draft to a leaf or a parent, is a procedure of the stages that define it. wio
does not know about it. It only checks the result. So a kind's templates and the
skills of its define stages are written together, as one package: the skills
know which templates the kind has, name them, and print them with
`wio templates show <name>`, and the agent rewrites the contract in the chosen
shape, keeping the Work's identity with `wio contracts skeleton`. wio does not
rewrite contracts itself.

`wio templates list` prints the templates grouped by kind, kinds and names in
sorted order, each template on a line with its name, an `[entry]` mark where
`[templates.kinds]` names it as the entry of its own kind, and its `shape`, with
its description under it as written. `--kind` limits it to one declared kind,
and `--json` prints one array of objects with `name`, `kind`, `shape`, `entry`,
`description` and `path`.

`wio templates check` checks the whole project's templates at once and prints
every problem with its place, or says that the templates pass; `--json` prints
the diagnostics as one array. An error exits 1, and a warning is printed and
exits 0. It judges:

- what finding the templates reports, as errors: a file that cannot be read, a
  block that does not close, a `kind`, `shape` or `description` of the wrong
  type, two files with one name and a templates directory that is missing or
  invalid, which is then the one error;
- the keys of the metadata: only `kind`, `shape`, `description`, `[actions]` and
  `[contract]` are known, a `[contract]` or an `[actions]` that is not a table
  is an error, and the keys under `[contract]` are free;
- the directive lists on the headings, with the file, the line and the column of
  each wrong one, and a list on a heading that is not level 2;
- the names in `[actions]`: an action, a stage preset or a stage that the config
  does not declare, and a value that is neither a name nor a list of names;
- the kinds: a template whose kind is not declared, an entry template that does
  not exist and an entry template of another kind than the one it starts;
- a `##` heading that a template repeats, ignoring case, which is a warning and
  the only one.

A template that finding the templates could not build, such as one with no
`kind`, is reported by that error and judged no further, so its other problems
show once it is fixed. Diagnostics are ordered by file, line and column, with
numbers compared as numbers. `wio config check` checks only the shape of the
`[templates]` table and reads no template, so a project without templates passes
it, and a contract is judged against its template by `wio contracts check`.

Anyone can add a template, and with it a kind, and that is the main extension
point for projects.

### Directives

Directives tell wio what a contract's sections mean: which are mandatory, what
their content must look like, and which ones children inherit. A directive
list is an HTML comment that opens with `<!--`, optional whitespace and the
lowercase `wio:`, and ends the heading, with the directives separated by
commas. A contract's directives have one source: its template if it names one,
and otherwise its own `##` headings, in the same grammar:

```markdown
## Purpose <!-- wio: required -->
## Glossary <!-- wio: inherit -->
## Acceptance criteria <!-- wio: required, items>=1, pattern=AC-\d+ -->
```

They are invisible when the template is rendered, readable in the source, and
parseable by a markdown parser. The grammar is small:

| Directive | Meaning |
| --- | --- |
| `required` | The heading is present in the contract. It says nothing about what is under it. |
| `items>=N` | The section holds at least `N` items. |
| `pattern=<regex>` | The section's items match the regular expression, and the matches are their **item ids**. |
| `inherit` | The section is inheritable: a descendant's resolved view includes it ([Inheritance, computed](#inheritance-computed)). |

`wio templates directives` prints this grammar: every directive with its syntax,
its meaning and its examples, and then how several directives are combined in
one comment on a heading, separated by commas, as two indented sections, or as
one object with `--json` that holds the same two sections as the arrays
`directives` and `combining`. It prints what the directive parser's own table
and its entry for combining hold, in their order, so it cannot say anything
else than the parser accepts. It reads no file of the project and no config, so
it works outside a repository and with a project whose config has an error, and
it prints the same text on every run.

Sections are **optional until marked required**, so the agent can choose
sections based on what the Work needs. Authoring comments do not count as
content, so a Work fresh from its template passes a check that only requires
headings, and a template that wants content says so with `items`. What counts
as an item is set out under [Item ids](#item-ids).

A `pattern` is written in one of two forms. Plainly, it runs from the `=` to the
next comma or the end of the list, so it holds no comma. Between double quotes,
it runs to the closing quote and may hold commas. A literal `"` or `>` is
written `\x22` or `\x3e`, which `re` reads, so `-->` cannot occur inside a list.
The [grammar](../src/wio/formats/README.md#the-directive-grammar) gives the
rest.

### Item ids

Item ids are the only content of a section that wio keeps track of: the ids
that a `pattern` directive gives the items of a section, such as `AC-1`.
They let records and reviews say which parts of a contract a commit addresses
or a gate judged, without wio knowing what the parts mean. A template decides
which sections carry ids and what they look like; a workflow decides what they
stand for. In [wio's own workflow](workflow.md#2-what-a-contract-states) most
are acceptance criteria, but the engine treats every id alike, whatever its
section: the trailer that carries them is `Wio-Items` and the flag is
`--items`, and neither names a section.

- **Ids describe themselves.** A record lists ids without saying which section
  they come from, so an id must be unique in its contract. `wio contracts check`
  fails when two sections match the same id, when an id appears twice, or when
  an id holds whitespace or a comma, which separate ids in a record. Patterns
  stay free regular expressions: wio checks the ids a contract has, not whether
  two patterns could ever overlap, so templates are free to choose prefixes
  such as `AC-` and `A-`.
- **Ids belong to their Work.** `AC-1` of one Work and `AC-1` of another are
  different items. A Work's ids are those of its own sections only: an inherited
  section is context in a descendant's resolved view, and its ids are neither
  part of the descendant's ids nor checked against them, so a child can have a
  `C-1` of its own beside its parent's. A record of the child cannot cite the
  parent's items; work on them is recorded on the parent, and a child item that
  contributes to one tracks it ([Tracking items](#tracking-items-planned)).
- **Ids are citations, not policy.** wio checks that the ids a record or a
  review cites exist, and it stores, folds and shows them, but it never judges
  coverage, such as whether every criterion was delivered before a gate. That
  judgement belongs to a stage's skill and criteria, which can read the ids a
  stage addressed from wio's output. A template that wants coverage enforced
  has no directive for it yet ([Open points](#15-open-points)).
- **Items are found by one rule.** The items of a section are its subheadings
  one level below it, or else its top-level list items before its first deeper
  heading, and the id of an item is what the section's `pattern` matches at the
  start of its text. The
  [rule](../src/wio/formats/README.md#the-items-of-a-section) is in one place,
  so every reader of a contract finds the same items.

A contract that follows a template takes its directives from it, so a
template change reaches every contract that follows it and a contract cannot
loosen its own checks. A directive comment in such a contract is ignored, with
a warning that says so. A contract without a template may mark its own
headings `required`, `items>=N`, `pattern=...` and `inherit`;
`wio contracts check` validates them as it validates a template's, and its
`pattern` directives give its item ids.

A contract created from a template keeps the template's authoring comments in
its body, because they are the guidance the agent follows while it fills each
section in. Directives are removed at creation, because `wio contracts check`
reads them from the template. The `wio` metadata block stays.

### Checking a contract against its template

A contract is checked against its source of directives, and only against it:
the template it names, or its own headings when it names none
([Directives](#directives)). For a contract with a template:

- Because directives are removed from contracts, wio matches a contract's
  level-2 headings (`##`) to the template's headings by their text, ignoring
  case, surrounding whitespace and a trailing directive comment. Nothing else is
  normalized, so the match stays predictable.
- A `##` heading that the template does not have is a warning that names the
  template's closest section when there is one. A misspelled `## Constraint`
  would otherwise lose its inheritance without any error. Deeper headings are
  free.
- When a `##` heading is repeated, the first is the section, and in a contract
  the repeat is a warning and carries no items.
- A fresh Work must pass the check too, so what an entry template requires
  decides what a Work needs from its first commit. How strict each template is
  belongs to the workflow; [wio's own](workflow.md#from-draft-to-leaf-or-parent)
  is one example.
- Changing a template changes the checks for every contract that follows it. A
  template change is a reviewed change, and `wio contracts check` lists the
  contracts it breaks, so they are fixed in the same change or moved to a new
  template.

## 5. Nesting

### Parent and leaf

A Work either is a **leaf** (it has no child Works) or a **parent** (it has
child Works). Whether directories give Works parents at all is the
**hierarchy mode**, `[works] hierarchy` in the config: `"flat"` or `"nesting"`,
two exclusive modes. A missing key means `"flat"`, because most spec workflows
have no hierarchy of specs; any other value, or a value of another type, is a
config error. Either way the hierarchy is **computed** from the layout: there is
no `parent` field and no `children` list, because stored lists drift and
computed ones cannot. What makes a file a Work is the same in both modes
([Which files are Works](#which-files-are-works)).

Under **`nesting`**, directories are the hierarchy:

- A directory holds at most one Work, in a marked file of any name. When a
  directory holds two or more marked files, none of them is a Work, and
  `wio contracts check` reports one error that names them all.
- A marked file directly in the Works directory is not a Work, because it would
  be the parent of every Work, and `wio contracts check` reports it as an
  error. The Works directory may hold an unmarked file, such as a `README.md`
  index for people.
- A Work's parent is the Work of the nearest directory above its own that holds
  exactly one Work, and its children are the Works whose parent it is. A
  directory whose marked files collide therefore gives no parent until the
  collision is resolved.
- A file beside a Work, in the same directory, is never its child: in spec
  tools the files of one directory are parts of one unit.

Under **`flat`**, no Work has a parent or children, and any number of Works may
share a directory. What a hierarchy gives therefore gives nothing:
`@descendants` resolves to nothing, and the config's `@descendants:<action>`
in `after` and `invalidated_by` matches nothing and warns about nothing; no
Work inherits a section, because no Work has an ancestor; the cycle check sees
only `depends_on`. What a template's `shape` means is the workflow's, and wio
does not compare it with the tree in either mode.

In both modes, a directory between the Works directory and a Work need not be a
Work: a plain directory only groups files, so a project can group its spec
files as it likes.

Under `nesting`, `wio contracts show` adds two reasons to those that
[Which files are Works](#which-files-are-works) lists, in wording that is
provisional: a marked file in a directory that holds another is not a Work, and
its reason names the others; and a marked file directly in the Works directory
is not a Work, and its reason says why.

Changing the mode rewrites no file and keeps every record and every
`depends_on`, because they refer to ids. What follows from the hierarchy
changes with it: parents and children, the implicit dependency of a parent on
its children, the inherited sections, and what `@descendants` and
`@descendants:<action>` resolve to. Switching to `nesting` makes errors of each
directory that holds two marked files and of each marked file directly in the
Works directory, until they are moved.

### Splitting

The Work tree divides the work as its contracts do. It does not have to mirror
the module tree or the directory tree of the code.

When to split a Work, how the split is carried out, and whether the pieces
become nested children or siblings, a **sibling split** that both modes allow,
is a procedure that a stage and its skill own. wio only reads the result: the
directory layout and the metadata.
[wio's own workflow](workflow.md#when-to-split) shows one such procedure.

### Roots of a Work

A **root** is a set of directories with one toolchain, whose rule presets select
the rules for its code ([Roots and rulesets](#9-roots-and-rulesets)). A Work
names the roots it touches in `roots`, using the names the config gives them.

- A Work's roots are exactly the ones it lists, for a leaf and a parent alike.
  Nothing is added implicitly, so a parent's stages get the rules of the roots
  its author chose, however large its subtree is.
- A parent can list `@descendants` to include the union of its descendants'
  roots, computed recursively: a child that is a parent contributes whatever its
  own `roots` resolve to, so a parent in the middle of the tree decides what it
  passes upward. `@descendants` combines with explicit roots:

  ```toml
  roots = ["api", "web"]              # exactly these
  roots = ["@descendants"]            # the union of the descendants' roots
  roots = ["e2e", "@descendants"]     # the union, plus e2e
  ```

  A template sets the default, so a parent template can use
  `roots = ["@descendants"]`. A parent whose roots leave out a root that one of
  its descendants uses gets a note from `wio contracts check`, not a warning,
  because a narrower list may be intended. A Work without children that lists
  `@descendants` gets a warning, because the special value resolves to nothing
  there, for example after a parent is demoted to a leaf. The warning holds in
  both hierarchy modes ([Parent and leaf](#parent-and-leaf)).
- A `roots` list is a set: the order of its entries means nothing, and a name
  listed twice counts once. Nothing in the output depends on that order
  ([The context compiler](#11-the-context-compiler)).
- An empty `roots` list and a missing one mean the same: no roots. Templates can
  therefore keep `roots = []` as a placeholder.
- `roots` may be empty. That is not an error in `wio contracts check`. When a
  stage selects rules by the Work's roots
  ([Which roots a stage selects](#which-roots-a-stage-selects)), `wio context`
  emits a warning and selects no rules rather than refusing the run
  ([context checks](../src/wio/context/README.md#refusing-what-cannot-be-trusted)).

How many roots a leaf may have is a choice of the workflow. A workflow can ask
for exactly one root per leaf, so that a Work spanning a FastAPI backend
and a Next.js frontend becomes a parent with one leaf per root. wio does not
enforce it.

### Inheritance, computed

A child often needs constraints that its parent states. Instead of copying them
into each child, a parent's template marks sections as **inheritable** with the
`inherit` directive on their headings:

```markdown
## Glossary <!-- wio: inherit -->
## Constraints <!-- wio: inherit -->
```

To resolve a Work, wio walks up its parents
([Parent and leaf](#parent-and-leaf)). Each ancestor passes on the sections
that its source of directives marks `inherit` ([Directives](#directives)): the
template its `template` field names, whose marked headings wio matches to the
ancestor's sections by heading text, as in
[Checking a contract against its template](#checking-a-contract-against-its-template),
or its own headings when it names no template. An ancestor whose source marks
nothing passes nothing on, and the walk goes on to the ancestors above it.
What a Work inherits does not depend on whether it names a template itself.
Under `flat` no Work has an ancestor, so `inherit` passes nothing on and is
neither an error nor a warning ([Parent and leaf](#parent-and-leaf)).
`wio contracts show` prints the Work together with those sections, and so does
the resolved contract in a bundle
([The context compiler](#11-the-context-compiler)). The agent reads one resolved
view and never needs to open whole parent contracts. The view is the Work's
own contract, then, for each ancestor that passes a section, nearest first, a
`## Inherited from: <title> (<id>)` heading and that ancestor's sections, each
demoted by one level, so an inherited section names the ancestor it comes from.
[The resolved view of a Work](../src/wio/contracts/README.md#the-resolved-view-of-a-work)
says how it is built.

A leaf's own Constraints section holds only the constraints the leaf adds. The
inherited ones are not restated, so they cannot drift.

Marking individual items, by their ids, as inheritable is possible later.

### Dependencies

A Work can depend on other Works. Its metadata has an optional `depends_on`, an
array of Work ids:

```toml
depends_on = ["a7b2c4", "k3m9xq"]
```

- Dependencies are ids, never paths, so moving or renaming a Work's directory
  breaks nothing. The hierarchy mode gives the parents, and `depends_on` adds
  an ordering graph on top of them. Nesting only decides what is inherited;
  `depends_on` works the same for children and siblings, in either mode.
- `wio contracts check` verifies that every id exists and that there are no
  cycles. Under `nesting`, each parent also depends implicitly on its
  children, and that edge counts too.
- A `depends_on` id that is not an active Work in the tree is verified against
  git history using the dependent's `@dependencies:<action>` prerequisites
  ([Checking the Works](../src/wio/contracts/README.md#checking-the-works)).
  When the dependent has no `@dependencies:<action>` target, or when no
  effective record exists for that id in first-parent history, it is an
  **error** (`The dependency <id> is not a Work`). Otherwise, wio checks the
  retired Work's history solely against the `Wio-Pipeline` recorded on its
  latest fresh effective record for that action (with no candidate-template
  fallback), honoring reverts, `invalidated_by` and `completion_ref` while
  bypassing unconfirmed human gates: a missing `Wio-Pipeline`, a stage absent
  from `config.stages`, or a malformed `Wio-Pipeline` fails verification, while
  a satisfied retired dependency passes silently and an unsatisfied, unlanded
  or unverifiable one reports an error with guidance.
- Which actions wait on `depends_on` is configured by `@dependencies:<action>`
  in an action's `after` list
  ([What `wio next` proposes](#what-wio-next-proposes)): a workflow can hold
  back delivery on `@dependencies:deliver`, hold back definition on
  `@dependencies:define`, or let independent actions proceed in parallel. A
  listed dependency applies to the Work that lists it and to no other: a
  parent's dependency holds back only that parent, and a child that needs the
  same Work lists it itself. So the graph is exactly the listed edges plus each
  parent's implicit dependency on its children, and that is the graph the cycle
  check walks. A sibling may build on one child of a parent while the parent's
  integration waits for the sibling.

### Tracking items (planned)

This is planned and not yet implemented.

A parent's items, such as its acceptance criteria, are usually established by
its descendants together, and the parent is written before they exist. So the
link runs from the child upward: an item of a Work can track an item of
another Work, such as a parent, a grandparent or a sibling. The links live in
the contract's metadata block, in a `[tracks]` table keyed by the Work's own
item ids:

```toml
[tracks]
AC-1 = ["31as8f AC-3"]
AC-2 = ["31as8f AC-3", "871df7 AC-4"]
```

- To track means to contribute to, not to be enough for. Several children
  together establish one parent item.
- `wio contracts check` verifies that every referenced Work and item exists,
  so a change that removes an item shows up as a dangling link.
- The parent never lists its children. The items that track a parent item are
  computed from the descendants.
- A parent item that nothing tracks is a warning, not an error. Some items are
  established only by a stage of the parent itself.
- Records carry no extra trailer for this. Their `Wio-Items` together with
  the contract's links gives the same information.
- Inherited sections, such as a parent's constraints, are not covered. They
  are inherited, not traced.

The exact shape of the table is open. A flat table with one string per target,
as above, is the simplest. Nested tables per target Work, such as
`[tracks.31as8f]` with `AC-1 = ["AC-3"]`, keep the Work id and the item id as
separate pieces of data.

## 6. Actions

### What an action is

An action is a named kind of work done on a Work. wio has no built-in actions.
The config declares them, each with a description:

```toml
[actions.define]
description = "Turn an intent into a contract, and split it when needed."

[actions.deliver]
description = "Build what the contract says."
```

The description is written for agents, like a skill's description: an agent
reads it to choose the action that fits what the user asked for. `wio contracts
show` lists a Work's actions with their pipelines, and leaves the description to
the config.

An action can be **on demand**:

```toml
[actions.ratify]
on_demand = true
description = "Update a contract to match what was built, without reworking anything."
```

`wio next` never proposes an on-demand action; the driver runs it on purpose.
That is all `on_demand` means. Its records count like any other's, so an action
that lists it in `invalidated_by` becomes stale after it, and listing it in
`after` is an error unless the on-demand action declares a `completion_ref`
(in which case dependents wait for the driver to run and land it). `wio
contracts show` marks it. The default is `false`.

`define`, `deliver`, `amend` and `ratify` are the actions
[this repository uses](workflow.md), and they are only examples. Nothing in the
engine sets one action apart from another, so a project can add as many as it
needs.

An action's **pipeline** is either a **stage preset** (an ordered list of
stages, by its id) or a list of **stage names**. In both, some stages may be
gates.

An action can configure a `prolog` and an `epilog` as TOML strings.
`wio next` presents the prolog as setup and the epilog as a handoff. The
[advisor guarantees](../src/wio/next/README.md#guarantees) describe when those
instructions appear.

An action can also configure `completion_ref` as a fully qualified git ref
under `refs/` (for example `refs/remotes/origin/main`; shorthand names,
wildcards, SHAs, and revision expressions are rejected by `wio config check`).
When set, `wio next` checks that the current run's consumed stage records match
by `(commit, position)` on both `HEAD`'s and the ref's `--first-parent`
histories, distinguishing `local_incomplete`, `no_stage_records`,
`ref_unavailable`, `awaiting_ref`, and `landed`. Any outcome other than
`landed` blocks dependent actions (and terminal completion) with
`completion_blockers` while keeping any available `epilog` visible.

Because both `HEAD` and the configured ref are read with `--first-parent` all
the way back to the root commit, unrelated PRs landing later on the ref do not
break matching, and squash merges, rebase merges, and fast-forward merges all
work once the delivery checkout includes the landed commit(s). A `--no-ff`
merge commit works only when the merge commit message itself carries the folded
`Wio-*` trailers, because `--first-parent` visits the merge commit and skips
its second-parent branch commits.

### Where the pipeline comes from

A contract follows a template, and the template's `[actions]` give the default
pipeline of each action. A contract may carry its own `[actions]`, and **each
action it names replaces that action of the template**. The actions it does not
name are inherited:

```toml
[actions]
deliver = ["implementation"]
```

This is how a small leaf skips the stages a large parent needs: its delivery is
shorter, and its `define` and `amend` actions are still the template's. An
empty list removes an action from the Work, such as `define = []`, and a
contract can add an action the template does not have, as long as the config
declares it. A contract's `[actions]` customizes its pipelines and has no other
meaning.

A string value is a stage preset id and an array is a list of stage names, so a
one-stage pipeline is a one-element array. Action names, stage names and stage
preset ids must exist in the config. A contract that names stages is free to
skip any of them, including gates. Hygiene is the project's business, and
guidance and stage presets can encourage good practice.

A contract without a template takes its default actions from
`[works.defaults.actions]` in the config, and its own `[actions]` replace them
one action at a time, in the same way. The defaults are not a template: they
have no name, kind, body, directives or `shape`, and no contract can name them
in `template`. They apply only to a contract without a template and are never
layered under a named template, so every contract has one source of default
actions. They are checked as a contract's `[actions]` are: their actions, stage
presets and stages exist; an empty list there is the same as leaving the action
out. A contract with neither a template nor defaults needs its own `[actions]`,
and a Work that resolves to no action is an error
([Invariants wio checks](#invariants-wio-checks)).
`wio contracts show` says where each of a Work's actions comes from: the
contract, its template or the config defaults.

```toml
[works.defaults.actions]
deliver = ["implementation"]
```

Inherited actions follow the template when it changes. The actions a contract
overrides stay as the contract states them, and wio does not update them when
the template or the config changes. `wio contracts check` reports names that no
longer exist.

### Procedures belong to stages

Splitting a Work, promoting a leaf to a parent, demoting a parent, moving a
Work from its entry template to its final one: these are procedures. Each is a
stage with a skill, and wio does not know how they work. wio has no concept of a
stub, a draft or a level, and it does not know whether a Work is "defined".
Which actions a Work has done is progress, and progress is read from history
([Records](#records)).

What wio does is provide context to each stage, select its rules, log what
happens and check invariants afterwards.

### What `wio next` proposes

`wio next` proposes the next action and stage for active Works from the
effective records in git first-parent history
([advisor guarantees](../src/wio/next/README.md#guarantees)). It is read-only
and advisory: the driver may still run another stage or action.

- Records are read along `HEAD`'s first-parent history, oldest first, dropping
  reverted commits (and restoring them on revert-of-revert) and skipping
  malformed records and `Wio-Work: none`.
- Actions are considered in the order that `after` gives, breaking ties
  alphabetically by name so the order never depends on file layout. An action's
  `after` entries may name another action of the same Work,
  `@dependencies:<action>` (that action on every Work in `depends_on`), or
  `@descendants:<action>` (that action on every descendant). `wio config check`
  rejects same-Work `after` cycles, invalid `@` prefixes, undeclared actions,
  and plain `after` entries naming an `on_demand` action without a
  `completion_ref`. When a proposed action's scoped `after` target is not yet
  complete (or has not landed on its `completion_ref`), `wio next` marks the
  Work `blocked` with its blocking Work ids and any `completion_blockers`.
- Unstarted `on_demand` actions are skipped. Once an `on_demand` action has a
  fresh record in its latest cycle, `wio next` continues proposing its
  remaining stages and gates until the pipeline passes.
- An `@` prefix in `invalidated_by` other than `@descendants:` and
  `@dependencies:` produces a note in `wio config check` and is ignored.
- A stage is **current** when it has a record, and its latest record is newer
  than the latest record of every earlier stage in the same pipeline. When an
  earlier stage is done again after a back-edge, the stages after it stop being
  current, and `wio next` proposes them again.
- A record says that a commit is work on a stage, not that the stage is finished
  ([Records](#records)). So after the first commit of a stage, `wio next`
  proposes the stage after it. Whether the work is really done is the driver's
  call, and the next gate's result is the only judgement the history holds.
- An action can declare what **invalidates** its work:

  ```toml
  [actions.deliver]
  after = ["define", "@dependencies:deliver", "@descendants:deliver"]
  invalidated_by = ["define", "amend", "@descendants:deliver"]
  ```

  A stage of such an action is current only if its latest record is also newer
  than the latest record of everything in `invalidated_by`:
  - a plain name is that action of the same Work, on demand or not;
  - `@descendants:<action>` is that action on any descendant of the Work, at
    any depth, so a parent's delivery becomes stale when one of its descendants
    is delivered again;
  - `@dependencies:<action>` is that action on the Works in `depends_on`.

  An amendment therefore makes every `deliver` stage stale, and `wio next`
  proposes delivery again from its first stage. This is coarse: it cannot tell
  which stages a change really affects, and the driver can skip ahead. Tracking
  items could make it finer later. `invalidated_by` implies no order and `after`
  implies no staleness, so `deliver` lists `define` in both, because it is
  ordered after definition and also redone after it. Without `invalidated_by`,
  nothing invalidates an action. Names that start with `@` are reserved, as in
  `@work`, so they cannot clash with an action's name.
- Only stages in the Work's current pipeline count. Records of a stage that the
  pipeline no longer contains are ignored, for example after a leaf is promoted
  to a parent with a different pipeline.
- On a gate stage, only `pass` lets the next stage start; any other result
  (such as `fail` or `unknown`) proposes the previous stage again (or retries a
  first-stage gate). A gate with `judge = "human"` requires `Wio-Judge: human`,
  unless `WIO_AUTO` is enabled to bypass unconfirmed human gates without
  bypassing agent-judged gates or explicit non-`pass` records.

In a workflow like [wio's own](workflow.md), defining runs top-down and
delivering runs bottom-up over a tree. A parent is defined before the Works its
split creates, and a parent is delivered after its children. The leaves to
deliver, with `depends_on`, form a graph that can be sorted into batches, and
the Works in one batch can run in parallel, for example
`(("32sa4k", "97fqmz"), "213asx", ("8asd2w", "732sfa"))`.

Stages of different Works do not interleave. A boundary that several leaves
share is extracted as a leaf of its own and delivered first, and the other
leaves depend on it.

### Invariants wio checks

`wio check` runs the project's config, templates, contracts, rules and lockfile
checks together (each also available through `wio config check`,
`wio templates check`, `wio contracts check`, `wio rules check` and
`wio lock check`). They verify mechanically what wio relies on, and do not
judge how a workflow is built:

- Every template a contract names exists, and its kind is a declared kind.
  Every kind's entry template exists and has that kind.
- A directive comment in a contract that follows a template is a warning, and
  a contract without a template has directives that parse
  ([Directives](#directives)).
- No two contracts share an id, and an id holds no whitespace or comma and is
  not `none`, which a record could not carry. `[works] hierarchy` is `"flat"` or
  `"nesting"`. Under `nesting`, no directory holds two or more marked files,
  and no marked file sits directly in the Works directory
  ([Parent and leaf](#parent-and-leaf)).
- Every marked file's metadata block can be read, and its marker, when it has
  one, names a version wio knows
  ([Metadata forms](#metadata-forms)).
- The actions a contract resolves to are not empty, and each pipeline has at
  least one stage. An empty list in a contract's `[actions]` removes that
  action; it is not an empty pipeline. Work with no stage to run belongs in a
  ticketing system, not in the repository.
- Every action name, stage preset id and stage name in a template, a contract or
  `[works.defaults.actions]` exists, same-Work `after` has no cycle, scoped
  `after` entries use `@dependencies:<action>` or `@descendants:<action>` with
  a declared action, plain `after` names no on-demand action unless it declares
  a `completion_ref`, the names in `invalidated_by` are declared actions with a
  known prefix, and every stage's skill can be found.
- Every root a contract or a stage names is a root in the config. The config
  keys roots, stage presets and actions by name, so TOML itself rejects a
  duplicate name.
- The paths the config names are normalized paths inside the repository: the
  paths of a root, which are also unique within it, `[skills] paths`,
  `[templates] dir` and `[works] dir`.
- Every `depends_on` id is an active Work or a retired Work verified against
  git history for required `@dependencies:<action>` targets
  ([Dependencies](#dependencies)), and there are no cycles in the graph of
  listed dependencies plus each parent's implicit dependency on its children.
- No stage appears twice in one pipeline. Records key on the Work, the action
  and the stage, so two positions of one stage could not be told apart.
- Required sections are present, as the contract's directives say
  ([Directives](#directives)). In a contract that follows a template, a `##`
  heading the template does not have is a warning, and so is a repeated one. A
  template's `shape` is a free description, so wio does not compare it with the
  tree.

## 7. Stage

### What it is

A stage is one named step of working on a Work. It answers: *what is being
produced right now, and with which guidance?*

A stage definition has these parts:

| Part | Meaning |
| --- | --- |
| `name` | Identifier used in config, rules, records and logs. |
| `goal` | A short text that says what to produce. Used when the instructions fit in a few lines. Exactly one of `goal` and `skill` on non-human stages; forbidden when `judge = "human"`. |
| `skill` | A skill name, used instead of a goal when the procedure needs references, templates or scripts. Exactly one of `goal` and `skill` on non-human stages; forbidden when `judge = "human"`. |
| `rules_include`, `rules_exclude` | Optional. Which rules the stage adds and drops, after its roots' rule presets ([How a rule is selected](#how-a-rule-is-selected)). |
| `roots` | Optional. Which roots the stage selects rules from ([Which roots a stage selects](#which-roots-a-stage-selects)). Without it, the stage uses the Work's roots. |
| `gate` | Optional. `true` when the stage judges an artifact, so each of its records carries a result ([Gate](#8-gate)). |
| `judge` | Optional, for a gate. `"human"` when a person must judge it ([Gate](#8-gate)). |
| `session` | Optional. `"fresh"` when the stage needs a new session, `"any"` by default (see "Sessions" below). |
| `next_metadata` | Optional. Free-form orchestrator metadata emitted by `wio next` when this stage is ready; `None` by default (see "Sessions" below). |
| `harnesses.<name>` | Optional. Per-harness overrides for `session` and `next_metadata` under `[stages.<name>.harnesses.<name>]` for harnesses declared in top-level `harnesses` (see "Sessions" below). |

```toml
[stages.define]
skill = "wio-define"
roots = ["contract"]

[stages.architecture-review]
goal = "Review the typed boundaries against the contract."
rules_include = ["py.review"]
gate = true
session = "fresh"
next_metadata = "model=flash; read-only"

[stages.architecture-review.harnesses.codex]
next_metadata = "model=luna; effort=low"
```

A stage's `session` and `next_metadata` can vary by harness
([Sessions](#sessions)).

A non-human stage has exactly one of a goal and a skill: with both or with
neither, `wio config check` reports an error, so moving a stage from a goal to
a skill means replacing the key and no goal silently stands in for a missing
skill. A stage with `judge = "human"` is a pure human approval gate and sets
neither `goal`, `skill`, nor `session = "fresh"`, because no reviewer session
runs for it. A stage with a skill hands its procedure to that skill. The engine
does not care which; it prints the goal, confirmation guidance or skill
pointer, and compiles the rules.

wio does not load or run skills, but it finds them, so it can check that a
stage's skill exists and tell when it changed. A skill is a directory named
after it that holds a `SKILL.md`, which is the shape harnesses use. A skill
belongs to the repository, so wio never looks in the user's home. It looks in
this order, and the first match wins:

1. the directories in the config's `[skills] paths`, such as
   `paths = [".agents/wio/skills"]`, for skills meant only for wio, which no
   harness loads by default and whose descriptions therefore never take up an
   agent's context;
2. the project directories `.agents/skills` and `.claude/skills`. Other
   harnesses' directories are added through `[skills] paths`, because wio keeps
   no built-in list of them.

`wio config check` fails when a stage names a skill that none of them holds,
and a `[skills] paths` entry must stay inside the repository.

Stage names are global in the config, so the same stage can appear in the
pipelines of several actions. That is why every command, record and event
names the action as well as the stage.

### Why stages exist

Staging lets a cheap artifact be reviewed before an expensive one is built. A
typed signature costs a few lines to produce and a few seconds to review. The
implementation behind it costs far more. If the signature is wrong, only the
signature is redone.

The engine does not decide which stages exist. Projects define stages in the
config file. A project may have one stage or twelve. A single-stage contract is
valid, and its session still gets the contract and the rules.

### Stages are not a pipeline

Real work goes back and forth. Implementation may show that the architecture
needs redoing. A review may send the work back one step. The engine therefore
treats stages as a **set of named steps**, and the order is a stage preset
([Stage presets](#13-stage-presets-process-built-on-the-engine)) that a
driver follows, not a rule the engine enforces.

### Who knows which stage is current

Nobody stores it. "Which stage is the Work at" is a decision, not a fact that
the repository can answer. A stage may have produced a valid artifact that did
not pass its review, and with back-and-forth the answer is not even monotonic.
So the **driver** names the stage: a human or an orchestrator. The
command that starts a session (`wio context`, given the Work, the action and the
stage) is the declaration. What the history can say is which stages left a
record, and `wio next` proposes from that
([What `wio next` proposes](#what-wio-next-proposes)).

### Sessions

A stage may require a **fresh session** (`session = "fresh"`). Reviews need
one, because a reviewer who shares the author's context shares the author's
blind spots. Otherwise `session = "any"` (the default) lets a harness continue
from the previous stage, which saves tokens because the contract and rules are
already loaded.

Different agent harnesses expose different capabilities, so a stage can also
declare `next_metadata` (a free-form string for orchestrators and drivers) and
per-harness overrides under `[stages.<name>.harnesses.<harness>]` for both
`session` and `next_metadata`:

- `wio config check` rejects unknown `<harness>` keys absent from top-level
  `harnesses` and forbids `session = "fresh"` overrides on
  `judge = "human"` gates, while allowing `next_metadata = ""`.
- Any field omitted from a harness override inherits the stage's top-level
  default, and `next_metadata = ""` clears a stage default to `None`.
- `wio next` (and `wio next --json`) resolves `session` and `next_metadata`
  for the active harness using the top-level `harnesses`,
  `WIO_PREFER_HARNESS`, and `prefer_harness` rules in
  [shared stage resolution](../src/wio/formats/README.md#stage-settings-resolution),
  falling back to stage defaults when no single harness resolves, and emits
  them without adding a `harness` key.
- `wio context` resolves `session` for the active harness in the bundle header
  and never emits `next_metadata`, so orchestrator hints never enter worker
  context.

## 8. Gate

### What it is

A gate is a point where work stops until the driver decides what comes next.
The engine records how the artifact fared, and nothing about the decision.

In the engine a gate is not a separate object. It is a stage marked
`gate = true`, whose job is to judge the previous stage's artifact, and every
record of it carries a **result** from the `gates.results` vocabulary in the
config ([Records](#records)). It is a normal stage with its own rules, such as
reviewer-only ones, and usually a fresh session. The mark lets wio require the
result: `wio trailers` refuses a gate's record without one, and a stage that is
not a gate cannot record one. The bundle's header says when a stage is a gate.

Who judges is the workflow's business. A review can be done by an agent in a
fresh session with different rules, or by a human. A gate with
`judge = "human"` is a pure human approval gate: it sets neither `goal`,
`skill`, nor `session = "fresh"`, so no reviewer session runs for it, and
`wio context` renders confirmation guidance (or notes when `WIO_AUTO` bypasses
confirmation). A review that changes no files records its result in an empty
commit.

A gate's record says who judged it, in `Wio-Judge`. A commit's author cannot,
because agents commit under the person's git identity and a squash merge gives
a pull request one author. A record without `Wio-Judge` was judged by a human,
so a person who records a result by hand adds nothing. `wio trailers --result`
always writes the trailer: `agent` by default, because agents run the tool, and
`human` with `--judge human` when a person judged, whether they ran the command
or told the agent to record their decision. A gate with `judge = "human"` needs
a human's judgment, and the bundle's header says that a person must judge.
`wio trailers` does not refuse `agent` for it, while `wio next` requires a
`pass` record with `Wio-Judge: human` to pass a `judge = "human"` gate—unless
`WIO_AUTO` is enabled, which bypasses unconfirmed human gates without writing a
human record to history or bypassing explicit non-`pass` records. `Wio-Judge`
is a stated claim, not a proof: an agent could type `--judge human`. But the
claim is explicit and reviewable, and the tool's default cannot produce it by
accident.

There is no gate object to learn and no approval flag, only stages marked
`gate = true` that record a result.

A gate is also where wio's first need is met: a human can confirm what is
wanted before expensive work starts.

### What a gate decides

The gate records one of the results the config declares, and the result only
says how the artifact fared. What follows a result, whether the work goes on,
goes back to an earlier stage (a **back-edge**) or the contract changes, is the
driver's decision, which no record states. What each result means, and what a
good gate looks like, are the [workflow's](workflow.md#6-gates).

### What the engine enforces

The engine describes gates, proposes next steps through `wio next`, prints
session advice in `wio context`, and records results through `wio trailers`. It
does not block a driver from running another stage. Hard enforcement (for
example refusing to start a stage whose gate did not pass) belongs to an
orchestrator, which keeps its own run state outside the repository.

## 9. Roots and rulesets

A **root** is the directories that a set of rules applies to. In a
single-language repo the code is one root. In a monorepo with a backend, a
frontend and Terraform, there are three roots with three different toolchains
and three different sets of guidance.

A **ruleset** is a reusable collection of rule files, for example `py` or
`mattpocock`. The repo's config gives each root the **rule presets** that select
its rules ([Rule presets](#rule-presets)), and a root's rule presets bind
the rulesets they name to it:

```toml
[roots.api]
paths        = ["services/api"]
rule_presets = ["py.recommended", "backend"]

[roots.web]
paths        = ["apps/web"]
rule_presets = ["mp.recommended"]

[roots.contract]
paths        = [".agents/wio/works"]
rule_presets = ["contracts.authoring"]
```

A root is named by its table key, which contracts and stages use, and has
`paths`, a list of directories, and `rule_presets`, which take rule presets
only: a root reads as the guidelines of its code, and picking single rules lives
in rule presets that can be reused. Why bind at the repo level and not inside
the ruleset? Because a ruleset must work in any repo. It does not know where the
API service lives. The repo does. A root reaches a ruleset when its rule presets
name something in it, which is all the binding there is
([How a rule is selected](#how-a-rule-is-selected)).

A root is a **toolchain boundary**, not a kind of directory. Tests and sources
written in the same language under the same tools share a root. They differ by
the rules their stages select, not by root.

### The contract root

The contracts are a directory with their own tooling too, and the rules for
writing them (how to state a criterion, what an assumption is) are a ruleset
like any other. A project gives its rule presets to a root whose paths are the
Works directory, named `contract` in the example. A stage that writes or reviews
a contract selects that root with `roots = ["contract"]`, so a Work that has no
roots yet still gets the rules for writing contracts.
[wio's own workflow](workflow.md#the-contract-root) shows which of its stages
select it.

### Which roots a stage selects

Rules are selected by the root the stage edits. A stage's `roots` holds no
rules: it picks the roots that count, and each of them brings its
`rule_presets`:

| Stage's `roots` | Roots that count |
| --- | --- |
| *(not set)* | the Work's roots, from the contract, with `@descendants` expanded |
| `["contract"]` | exactly `contract`, whatever the Work's roots are |
| `["contract", "@work"]` | `contract` and the Work's roots |
| `[]` | none, so only [root-independent](#rulesets-on-disk) rules |

- A stage without `roots` uses the Work's roots, with `@descendants` expanded
  ([Roots of a Work](#roots-of-a-work)).
- A stage with `roots` uses exactly those. The entry `@work` stands for the
  Work's roots, so a contract review that checks criteria against real modules
  can use `roots = ["contract", "@work"]`. Root and action names cannot
  contain `@`, so the `@` values never clash with them.
- If the stage selects the Work's roots, without `roots` or through `@work`, and
  the Work has none, the selection that `wio rules` gives `wio context` includes
  no rule, whatever other roots the list names, and `wio trailers` cites no
  rule. A Work whose roots were never set gets no rules at the first stage that
  needs them. A stage that runs while roots are still being decided, such as a
  review of a parent whose children have no roots yet, should not select
  `@work`, or it gets none too. An empty `@work` that adds nothing would hide
  exactly that mistake behind the other roots' rules. A form for "the Work's
  roots, if any" can come later if a stage needs one.

### Paths

`paths` are descriptive. Rules are selected by root name, never by path, so
paths are used for three things:

- the header of each group of rules in a bundle, so the agent knows which files
  the rules are for ([The context compiler](#11-the-context-compiler));
- the roots that `wio contracts list` shows for each Work;
- `wio rules list --path <file>`, which answers "which rules apply to this
  file?": every root whose paths contain the file, then the rules of their
  rule presets, and the always fields, optionally with a stage's selection too
  ([Listing rules](#listing-rules)). An agent can ask it about a file it is
  about to change, and a driver can ask it when auditing the rules of a large
  repo.

Paths are plain directories, without globs, relative to the repo root.
`wio config check` verifies that they are normalized and stay inside the repo,
and that a root lists no path twice. A path that does not exist yet is a
warning, not an error, because a new root's directory is often created by the
Work that needs it. Roots may overlap: `repo = ["."]` and
`api = ["services/api"]` can coexist, and a file in both gets the rules of both
from `wio rules list --path`. Files outside every specific root, such as CI
configuration, belong to a root the project defines for them.

## 10. Rules

### What a rule is

A rule is one atomic instruction with a one-line reason: do X, or don't do Y. It
is a small markdown file.

```markdown
<!-- wio
code = "ARC001"
name = "adapters-return-typed-results"
-->

Adapters return typed results, not raw dicts.

Why: a dict hides the contract from the type checker, so drift appears at runtime.

Example: `fetch_user(id) -> User | NotFound`, not `fetch_user(id) -> dict`.
```

The metadata holds the code, the name and an optional one-line description, and
nothing about where the rule applies. Which stages see a rule is decided by the
roots and stages that name it
([How a rule is selected](#how-a-rule-is-selected)), so a rule copied from
another repository carries no labels that must be mapped onto this one's.

Everything after the metadata block is the rule's **body**, and the bundle shows
it exactly as written ([The context compiler](#11-the-context-compiler)). wio
does not parse it, so the author controls its formatting. A convention keeps
rules alike:

- The first paragraph is the instruction. `wio rules list` shows it as the
  rule's summary.
- A paragraph that starts with `Why:` gives the reason. An agent that knows why
  a rule exists applies it sensibly at its edges instead of literally.
- An optional paragraph that starts with `Example:`, which may be followed by a
  short code block, shows the rule applied. An example that needs steps or
  several files is a sign that the guidance is a skill.
- The body has no Markdown headings, because they would break the structure of
  the bundle it is injected into.

`wio rules check` checks the metadata, not the body, with one exception: a
Markdown heading in a body is a warning, because it is the one convention
whose violation breaks something other than the rule, the structure of the
bundle it is injected into. The rule is still selected and injected as written.

Rules are atomic so they can be combined freely. A long guidance document cannot
be filtered, but forty small rules can be filtered down to the seven that matter
right now.

What is **not** a rule:

- A procedure with steps, references or scripts is a **skill**.
- A mechanical check that a tool can enforce (formatting, a type error, an
  import cycle) belongs in the **tool's config**. If a linter already catches
  it, it should not cost tokens in the bundle.

What a project puts in its `AGENTS.md` is its own business. A rule that applies
to every stage can still be a rule, through `rules_always_include`
([How a rule is selected](#how-a-rule-is-selected)): it then reaches only wio
sessions, not everyone who opens the repository with an agent.

### Codes and families

Rules are identified the way linter rules are. A rule has a **code**, such as
`ARC001`, a **name**, such as `adapters-return-typed-results`, and a summary
(the first paragraph of its body). The letters of the code are its
**family**, which groups rules by topic.

- A ruleset declares its families. `wio rules new` assigns the number after the
  highest existing code in a family, and never fills a gap, so codes cannot
  clash inside a ruleset.
- Codes are unique within a ruleset, and two rulesets may use the same code or
  family. Everywhere outside its ruleset a rule is named with its ruleset, such
  as `mattpocock.ERR003`, and a qualified name is unique, so two rulesets bound
  in one repository never conflict over a prefix.
- The code identifies a rule within a ruleset as it currently is, and renaming
  the rule does not change it. It is not a permanent registry entry: rules are
  cheap to try and drop, and a deleted code may come back. So the events that
  cite rules record each rule's qualified code together with a hash of its
  file, and evidence never confuses two rules that shared a code, nor a rule
  with an edited version of itself.
- A rule file is conventionally named `<code>-<name>.md`, so listings of the
  directory sort by family, and `wio rules new` names it so. No command reads
  the file's name, so the code and the name are those of its metadata.
- Names are unique within a ruleset, as codes are.
- Wherever a rule is shown to a person or an agent, the code and the name appear
  together, so the code is never opaque.

### Rulesets on disk

A ruleset is a directory of rule files with a `ruleset.toml` manifest, which
declares its families and may declare rule presets. A ruleset's name is its
directory's name under `.agents/wio/rules/`. The name is a bare TOML key in
`[rulesets.<name>]`, so it follows wio's form for ruleset names: a lowercase
letter, then lowercase letters, digits, `-` and `_`. A directory there without a
`ruleset.toml` is an error, because its rules would otherwise be skipped without
anyone knowing.

```text
.agents/wio/rules/
  contracts/
    ruleset.toml
    CON001-purpose-says-why.md
    ACC003-state-the-boundaries.md
```

```toml
description = "How to write and review Work contracts."

[families]
CON = "Contract sections"
ACC = "Acceptance criteria"

[rule_presets.authoring]
rules_include = ["CON", "ACC"]

[rule_presets.review]
rules_include = ["authoring", "ACC009"]
```

A ruleset is data: it can be copied from another repository, and copied again
when it is updated. So nothing that a repository decides about a ruleset lives
in the ruleset's own files, and a ruleset's rule presets refer only to the
ruleset's own families, codes and rule presets, by bare name: a ruleset must not
depend on what else a repository has installed. A repository uses a copied
ruleset by naming its rule presets and codes, with nothing to map onto its own
names.

The config may give a ruleset a table, which is optional:

```toml
[rulesets.mattpocock]
alias = "mp"

[rulesets.process]
root_independent = true
```

- `alias` is a short name that works wherever the ruleset's name does in a
  reference. A ruleset has at most one alias, because several names for one
  ruleset make the config harder to search. An alias is shorthand for typing:
  records, bundles and `wio rules list` always show the canonical name, so
  renaming an alias never rewrites the history.
- `root_independent` marks a ruleset whose rules are about how to work rather
  than about code in a place, such as "fix the underlying problem". Roots do
  not filter its rules ([How a rule is selected](#how-a-rule-is-selected)).

Updating a copied ruleset can change what its rule presets hold, as it can add
rules to a family. The bundle id changes with the rules, so the change is
visible in the next session's header.

### Names and references

A reference names something to select. Its form tells its kind, so wio never
looks a name up to learn what it is, and a reader can tell at a glance:

| Kind | Form | Examples |
| --- | --- | --- |
| Ruleset name, alias | a lowercase letter, then lowercase letters, digits, `-` and `_` | `mattpocock`, `mp`, `contract-upkeep` |
| Family | uppercase letters | `ARC`, `PY`, `TSX` |
| Code | a family followed by digits | `ARC001`, `PY301` |
| Rule preset | a lowercase letter, then lowercase letters, digits, `-` and `_` | `docs`, `feature_rules`, `define-bugfix` |

- `<ruleset>.<item>`, with exactly one dot, names a family, a code or a rule
  preset of a ruleset: `mp.TSX`, `mp.TSX012` and `mp.docs` can never be
  confused.
- A bare name is a rule preset of the config, such as `feature_rules`. It has
  no dot, so it never clashes with a ruleset, an alias or anything inside one.
- Inside a `ruleset.toml`, a bare name is one of that ruleset's own items, and
  a qualified reference is an error.
- Names are case-sensitive, and a name of the wrong form is an error, so `Docs`
  is never guessed to be `docs`.

Each field takes the names it needs:

| Field | Takes |
| --- | --- |
| A root's `rule_presets` | qualified ruleset rule presets and config rule presets |
| `rules_always_exclude` | qualified codes and families |
| A stage's `rules_include` and `rules_exclude`, `rules_always_include`, and a config rule preset's fields | qualified families, codes and rule presets, and config rule presets |

A root names the guidelines of its code, so it takes rule presets. A veto names
exact rules, so editing a rule preset never widens it. The other fields compose
selections, so they take every kind of name.

### Rule presets

A **rule preset** is a named selection of rules, declared in the config or in a
`ruleset.toml`, with `rules_include` and `rules_exclude`:

```toml
[rule_presets.backend]
rules_include = ["mp.docs", "py.API"]
rules_exclude = ["mp.DOC004"]
```

- The table is keyed by name, so TOML itself rejects a duplicate name.
- A rule preset resolves to a set of rules before anything uses it: its
  includes, then its excludes. An exclude inside a nested rule preset therefore
  never reaches outside it.
- A rule preset may include other rule presets. A cycle between rule presets is
  an error that names the rule presets on the cycle, such as `api` and
  `backend`, because a cycle has no resolved set. A rule preset that excludes
  another is on a cycle too when that one includes it, because an exclude is
  expanded to know what it removes.
- Every ruleset has a rule preset `all`, which holds all its rules, so a root or
  an always field can take a whole ruleset while taking rule presets only. A
  ruleset cannot define a rule preset of that name.

A rule preset that several roots or stages share is how a repository says
something once. Three templates of one kind that need the same rules for
delivery give their `deliver` pipelines stages that include one rule preset, so
a change for every such Work is made once.

### How a rule is selected

Rules are selected by name, in four **layers**, applied in this order to the set
built so far:

1. **Roots**: the `rule_presets` of each root the stage selects
   ([Which roots a stage selects](#which-roots-a-stage-selects)).
2. **Stage**: the stage's `rules_include`, then its `rules_exclude`.
3. **`rules_always_include`**, at the config's top level.
4. **`rules_always_exclude`**, at the config's top level.

```toml
rules_always_include = ["process.FIX001"]   # "fix the underlying problem"
rules_always_exclude = ["mp.TSX012"]

[roots.api]
paths = ["services/api"]
rule_presets = ["py.recommended", "backend"]

[stages.implementation-review]
goal = "Judge the implementation against the contract."
rules_include = ["py.review"]
rules_exclude = ["py.DOC"]
```

- Within a layer the exclude runs after the include, so a layer can take a
  rule preset minus a few of its rules.
- The stage comes after the roots because it is the specific procedure: it can
  drop a rule its roots bring, such as an authoring rule a review does not need,
  and add one they do not, such as a reviewer-only rule.
- `rules_always_include` adds its rules over any exclude of the layers before
  it. "Always" then means always, and a default that a stage may drop belongs to
  a root or a stage instead. It is for project-wide rules: "fix the underlying
  problem", in a root-independent `process` ruleset, is the example.
- `rules_always_exclude` is the final veto. It takes codes and families only, so
  editing a rule preset never widens it.

The layers decide which rules are wanted. The roots decide which of them apply,
because a ruleset that is not root-independent is about code in a place:

```text
applies = selected by the layers
          AND (its ruleset is root_independent
               OR its ruleset is reached by a root the stage selects)
```

A root **reaches** a ruleset when the `rules_include` entries of its
`rule_presets`, with config rule presets expanded, name any family, code or rule
preset of that ruleset, even if excludes leave none of its rules selected.
Binding is then implicit: a separate list of rulesets on a root would repeat
what its rule presets already name, and it does not change when a rule preset's
contents do. A `rules_exclude` entry reaches nothing.

| Rule | Selected by the layers? | Ruleset | Roots the stage selects | Applies? |
| --- | --- | --- | --- | --- |
| `py.API001` | yes | `py`, reached by `api` | `api` | yes |
| `py.API001` | yes | `py`, reached by `api` | `web` | no, roots cut it |
| `py.API002` | no | `py`, reached by `api` | `api` | no, nothing selected it |
| `process.FIX001` | yes, always | `process`, root-independent | any, or none | yes |

- Eligibility is per ruleset, not per rule. If it were per rule, a stage could
  only narrow what its roots chose, and a reviewer-only rule from a code ruleset
  would be impossible. So `implementation-review` above adds `py.review` for a
  Work in `api`.
- `root_independent` is explicit. If a ruleset that no root reaches counted as
  root-independent, forgetting to bind `py` would leak its rules into every
  bundle.
- A stage with `roots = []` selects no root and gets only root-independent
  rules, because a stage about something other than code needs only the rules
  about how to work. A stage that selects `@work` for a Work with no roots still
  gets no rule, because an empty `@work` would hide a Work whose roots were
  never set
  ([Which roots a stage selects](#which-roots-a-stage-selects)).

```mermaid
flowchart LR
    rp["rule presets (config and ruleset.toml)"] -. "expand" .-> l1
    rp -. "expand" .-> l2
    rp -. "expand" .-> l3
    sr["roots the stage selects"] --> l1
    l1["1. their rule_presets"] --> l2["2. stage rules_include, rules_exclude"]
    l2 --> l3["3. rules_always_include"]
    l3 --> l4["4. rules_always_exclude"]
    l4 --> elig{"ruleset root-independent, or reached by a selected root?"}
    sr --> elig
    elig -- "yes" --> bundle["applies: in the bundle"]
    elig -- "no" --> cut["left out"]
```

Rules that follow an area of code belong to a root. A Work that touches legacy
billing code lists a `billing-legacy` root, and the rules come with the code:

```toml
[roots.billing-legacy]
paths = ["services/billing/legacy"]
rule_presets = ["billing.all"]
```

### Why only roots and stages select

No action, template or contract selects rules, and a Work's children inherit no
selection:

- One action runs different stages in different templates: a parent's
  `deliver` is not a leaf's. Rules for a whole action would reach stages they
  were never written for.
- Guidance for writing a contract of one kind belongs in its template's
  authoring comments and directives, next to the sections it is about.
- A procedure that only one kind needs is a stage of that template's pipeline,
  such as a `reproduce` stage in a bugfix template's `deliver`, and that stage
  selects the rules it needs. A different procedure is a different stage.
- Rules that a Work needs because of the code it touches belong to a root the
  Work lists, as `billing-legacy` above shows, not to the Work.

Rules about code thus live with the roots, rules about procedures with the
stages, and the rules every session needs in the always fields. A rule's
presence is explained by shared config that is reviewed once, never by
metadata one contract's author edited.

### Listing rules

`wio rules list` shows what any selection holds. Each flag applies the layers
its object owns, and the always fields apply whenever one of the four layers
does:

| Flags | Layers applied | Roots |
| --- | --- | --- |
| none | no layer, every rule | not applied |
| `--root <name>` | that root's rule presets, always fields | that root |
| `--stage <name>` | the stage, always fields | not applied |
| `--root` and `--stage` | the root's rule presets, the stage, always fields | that root |
| `--work <id>` | the rule presets of the Work's roots, always fields | the Work's roots |
| `--work <id> --stage <name>` | what `wio context` selects | the roots the stage selects for that Work |
| `--path <file>` | the rule presets of the roots containing the file, always fields | those roots |
| `--path` and `--stage` | as for `--path`, and the stage | those roots |

- References narrow every view. A reference names a ruleset, a family, a code or
  a rule preset, such as `demo.ARC`, and keeps the rules it delivers. A rule
  preset is inspected on its own with `wio rules list <ruleset>.<name>`, which
  applies no layer. A reference that names nothing is refused.
- `--not-selected` limits any view to the rules that no root, stage or always
  field includes. `wio rules check` does not warn about them.
- At most one of `--root`, `--path` and `--work` is given, because each decides
  the roots and two would conflict.
- `--work` needs no `--stage`: without one, the Work's own roots count, and the
  stage's `roots` decide which of them count when it is given.
- `--action` and `--template` are not flags, because neither owns a layer.
- The header names the layers applied, so a partial view never looks like a
  complete one. When roots are not applied, each rule that is not
  root-independent is listed with the roots that reach its ruleset.
- `--explain` gives each rule's source, such as
  `py.API002 ← root api ← backend ← py.API`, and why a rule is out: excluded by
  a layer, vetoed by `rules_always_exclude`, or cut by roots. Nested rule
  presets are otherwise hard to trace, and the bundle leaves the source out.
- `--json` prints the listing as one JSON object on one line with what the text
  holds. Every `wio rules` subcommand takes it.

`wio rules show <ruleset>.<code>` prints one rule: its qualified code and name,
its description when it has one, its file, and its body as the reader returns
it. The ruleset may be its alias, and a family, a rule preset, `all`, a bare
code or a code that does not exist is refused.

### Checking rules

Two commands report problems of rule selection, and what each reports follows
from what it reads. `wio config check` reads the config and the names of the
directories under `.agents/wio/rules/` and whether each has a `ruleset.toml`,
and nothing of a rule file. `wio rules check` reads the rule files and the
manifests, so it owns every check that needs them. A `rules_*` key on a
template or a contract is reported by `wio templates check` or
`wio contracts check`.

`wio config check` reports these errors:

- a reference to a ruleset or an alias that does not exist, or to a rule preset
  that the config does not declare, with the reference and where it is, and what
  exists;
- a name of the wrong form, a ruleset directory's name included, and an alias
  that is not in the form of a ruleset name;
- a directory under `.agents/wio/rules/` without a `ruleset.toml`, and a
  `[rulesets.<name>]` table with no directory there;
- a cycle between rule presets of the config;
- a family or a code in a root's `rule_presets`, and a rule preset in
  `rules_always_exclude`, because a field takes only the kinds of name it needs;
- a duplicate or clashing alias;
- a `rules_*` key a layer does not have, such as `rules_exclude` on a root or an
  always field below the top level of the config: it is a key the schema does
  not know, and a key there would be read by nobody.

It also reports a note that lists `rules_always_include`, because every session
receives those rules and a driver should see them. `wio rules check` reports
the rest, which needs the rule files:

Errors:

- a reference whose family, code or rule preset after the dot does not exist in
  the ruleset;
- a qualified reference inside a `ruleset.toml`;
- a ruleset that defines a rule preset named `all`, which is reserved for the
  whole ruleset;
- a root-independent ruleset that a root reaches, because a ruleset is about
  code or about how to work, not both.

Warnings:

- a selection, in a stage or in `rules_always_include`, from a ruleset that is
  not root-independent and that no root the stage can select reaches: for a
  stage with `roots`, those roots; for a stage that selects the Work's roots, or
  for `rules_always_include`, any root. Roots always cut such a selection, so
  the reference is dead;
- a rule in both always fields: the veto wins, but one of the two entries is
  usually stale;
- a Markdown heading in a rule body.

A rule that nothing selects is not a warning, and a ruleset that nothing reaches
or selects is not one either: `wio rules list --not-selected` lists the rules
that nothing selects.

An exclude of a rule its layer never included is not reported: excluding ahead
of a ruleset update is common, and a warning would be noise.

## 11. The context compiler

`wio context` is the piece that joins everything. It answers: *what should this
agent session read before it starts?*

Inputs: a Work id, an action and a stage. The Work always exists first: new work
starts with `wio contracts new <kind>`, which creates the Work from the kind's
entry template, and writing its contract then runs as stages of an action like
any other. `wio context` reads the contract and its ancestors, the stage
definition, the rule presets of the roots the stage selects, the always fields,
and the rule files.

Output, printed to the session:

1. Metadata, `bundle: <id>`, followed by a header naming the Work, action,
   stage, gate and session advice, rule count, body size in bytes and lines,
   and canonical command. The canonical command names the Work, action and
   stage, without options that only change where the bundle is written. For a
   skill stage the header also names the skill directory and its files hash.
   The 12-digit bundle id hashes the header and whole body, including their
   separator, but not the metadata. The skill's files therefore count through
   their hash in the header. References and scripts are part of a skill's
   procedure, so all its files count, but not symbolic links among them.
2. The stage's goal, human confirmation guidance for a `judge = "human"` gate
   (noting active `WIO_AUTO` bypass when set), or, for a stage with a skill,
   one fixed instruction to read it: "This stage's procedure is the skill
   `wio-define`. Read `.agents/skills/wio-define/SKILL.md` and follow it; its
   other files are in the same directory." The path is relative to the
   repository. The bundle does not include the skill's text, so it stays small
   and works with any harness that can read files, and a harness that loads the
   skill itself can use it as usual.
3. The resolved contract: the Work plus inheritable sections from its
   ancestors, without their metadata blocks and directive comments
   ([What it is](#what-it-is)).
4. The selected rules ([How a rule is selected](#how-a-rule-is-selected)).
   Root-independent rules come first, under `Rules for every root:`, because
   rules about how to work frame the rest. Then the rules are grouped by the set
   of roots they apply to, each group under one line that names the roots and
   the paths they have, such as `Rules for root api (services/api):`, or the
   roots alone when none of them has a path. The roots in that
   line are sorted by name, and the groups are sorted by their sorted root
   names, so the order of a `roots` list or of the config's tables never changes
   the bundle. Within a group they are ordered by ruleset, then by family, under
   the topic its `ruleset.toml` declares, such as
   `mattpocock: Error handling (ERR)`, then by code, so the bundle's bytes stay
   deterministic. A rule arrives through any number of rule presets, so it is
   grouped by its family, never by a rule preset: moving it between rule presets
   does not move it in the bundle. Each rule is a line with its qualified
   canonical name and its name, such as
   `mattpocock.ERR003 errors-carry-context`, followed by its body exactly as
   written. The items of this section, the group lines, the family lines and the
   rules, are separated by two newlines, or by the separator the config sets. A
   bare code would be ambiguous across rulesets, so gates and events cite rules
   by the same qualified name. A ruleset reached by two roots of the Work gives
   each rule once, in the group for both roots. The bundle does not say why a
   rule was selected: the agent needs the rule, and the bundle id then stays the
   same when rule presets are reorganised without changing which rules are
   selected, their roots or their text.
   `wio rules list --explain` gives the source
   ([Listing rules](#listing-rules)).
5. One fixed closing line: if the session's context was compacted, run the
   command from the header again.

The body follows the metadata and header, with a blank line between each. Its
nonempty parts are labelled `--- stage ---`, `--- contract ---` and
`--- rules ---`, and separated by blank lines from each other and the closing
line. The configured separator joins items within the rules section only.

Properties that matter:

- **Deterministic**: the same inputs produce the same bytes. This makes it
  testable with golden files and lets two evaluation runs be compared by bundle
  id ("these saw identical context").
- **Pull, not push**: the agent runs `wio context` itself as the first step of a
  stage. For new work the Work must exist first, so the first step is
  `wio contracts new`, run by the driver or by a stage's skill, and
  `wio context` follows. That works with any harness that can run a command, it
  makes the command the session's own declaration of its stage, and it lets the
  `context` event be written from inside the session, with the session's id. A
  wrong stage is caught by reading the header, which shows the Work, action,
  stage and goal first.
- **Loud failures**: a config error, incomplete Work tree, shared id lookup,
  unknown Work, action, stage or selected Work root, or a rules fault is an
  error. The
  [context component](../src/wio/context/README.md#refusing-what-cannot-be-trusted)
  describes which faults stop a run and their order. An empty bundle looks like
  success, so it is never produced by mistake. Zero matching rules is valid, and
  the header says so. A stage that is not in the pipeline of the given action
  for this Work is only a warning, because the driver decides. wio checks the
  pair: `deliver` with the stage `define` warns even though `define` is one of
  the Work's stages. A Work with no pipeline for the action is a warning too.
- **Explainable**: `wio rules list --explain` lists why each rule was included
  or excluded, without changing the bundle.
- **Sized**: harnesses truncate long command output, and a truncated bundle
  looks complete. The header states the body size in UTF-8 bytes. When
  `wio context` runs inside a detected harness session without `--output` or
  `--inline` and the full rendered bundle exceeds `[bundle] size_threshold` (or
  `[bundle.harnesses.<name>] size_threshold`, falling back to `4096` bytes when
  unset), it automatically writes `wio/<repo>/<bundle-id>.md` in the temporary
  directory, prints only that path on `stdout`, and emits a one-line `note:` on
  `stderr` reporting the byte count, path, and `--inline` (never `warning:` or
  `error:`); bare `--output`, explicit `--output <path>`, and failed writes emit
  no spill note. `--inline` forces standard output. On inline delivery, an
  explicit threshold emits a body-size warning when `bundle.size` exceeds it
  ([output delivery](../src/wio/context/README.md#output-delivery)). `--output`
  without a path writes to the same default temporary file. The temporary
  directory is `$TMPDIR` when that is set to a non-empty value, used as it is
  without a test: harnesses set it to a directory their sandbox lets the session
  write, which a configured path might not be. When `$TMPDIR` is unset or empty
  it is `/tmp` on Linux or `/private/tmp` on macOS, if a small test file can be
  written there; otherwise the command fails and says to set `$TMPDIR` or to
  pass a path. `--output <path>` writes where it is told, and a path inside the
  worktree gets a warning, because an uncommitted bundle can be committed by
  mistake and marks the tree as changed.
- **Lock-checked**: when `.agents/wio/wio.lock` exists, `wio context` compares
  it with the working tree before delivery, warns on drift or read errors
  without blocking, and records its `lock_id` in the `context` event
  ([The workflow lockfile](#the-workflow-lockfile)).
- **Once per session, and again when needed**: the bundle is injected at session
  start. If the harness compacts the context, the session runs the command
  again and gets the same bundle id. If the contract is amended afterwards, the
  session runs it again too, and gets a new bundle id, because the context
  changed. Hooks that do this automatically are harness integration, not part of
  the engine.

## 12. Contracts in the repo, progress in the history

The engine keeps a strict line:

| Lives in the working tree | Lives outside the contracts |
| --- | --- |
| Contracts | Which action and stage is current (the driver's decision) |
| Templates, rules, config | Whether a Work is done (a ticket, or the human) |
| Artifacts produced by stages | Which stages were done, with their results: records in the git history |
| | Event log: which sessions ran, which rules they received, review results |

The reason is a fixed-point problem. A commit cannot record a fact that only
becomes true after the commit lands (merged, approved, done). Recording such
facts in the files needs follow-up commits, and the follow-up commits need
recording too.

So there is no status field in a contract, no per-item state, and no stored
current stage. The working tree can still be queried for what is
**derivable**: the Work tree, each Work's roots, and what a contract inherits.
Which Works exist is whatever is in the working tree, committed or not.

A change to a contract is different from progress. An edit of a contract,
including its own `[actions]`, is made and reviewed in the repository like an
edit of any other file. Which stage the Work is in, and whether it is
truly done, stay outside.

Progress comes from two places: records in the git history, which are shared,
and the event log, which is personal.

### Records

A **record** says that a commit is work on a stage of one or more Works. It is
a paragraph of git trailers in the commit's message:

```text
Wio-Work: k3m9xq
Wio-Action: deliver
Wio-Pipeline: architecture, architecture-review, implementation, implementation-review, confirm
Wio-Stage: architecture-review
Wio-Items: AC-1, AC-3
Wio-Result: pass
```

| Trailer | Meaning |
| --- | --- |
| `Wio-Work` | The Work's id; several ids separated by a comma and one space, for Works that share the rest of the record; or `none` for a commit that belongs to no Work. Required. |
| `Wio-Action` | The action the stage belongs to. Required unless the Work is `none`. |
| `Wio-Pipeline` | The action's resolved stage pipeline, distinct stage names separated by a comma and one space. Emitted automatically by `wio trailers` (no manual flag) and required at commit time when the Work declares the action; forbidden on `Wio-Work: none`; optional in shape and post-hoc checks so legacy records stay valid. |
| `Wio-Stage` | The stage the commit works on. Required unless the Work is `none`. |
| `Wio-Items` | The item ids this commit addresses, of the Work's own sections, separated by a comma and one space. Optional. |
| `Wio-Result` | The gate's result, one of the `gates.results` in the config. Only for stages that judge an artifact. |
| `Wio-Judge` | Who judged a gate: `human` or `agent`. Optional; a gate's record without it was judged by a human. |

- **One record is one paragraph.** A commit message can hold several records,
  each in its own paragraph. Repeating keys inside one paragraph would lose
  which ids belong to which stage, so a record never does.
- **A record names one Work or a list of Works.** `Wio-Work: a7b2c4, k3m9xq` is
  shorthand for two records that are identical except for the id, in the order
  written, and the Work listed later counts as recorded later. A commit that
  serves several Works, such as the `review-contract` gate that approves a
  parent and its children together, writes one list when every other trailer is
  the same, and one paragraph per Work when anything else differs. The ids are
  separated by a comma and one space, as in `Wio-Items`. Nothing is listed
  twice, and `none` is never listed. A record of a parent says nothing about its
  children, because progress is read for each Work, action and stage on its own.
  Two cautions follow from that. The order of the ids matters when one Work's
  staleness depends on another's record
  ([What `wio next` proposes](#what-wio-next-proposes)), so list dependencies
  and children before the Works that depend on them. And item ids belong to
  their Work, so `Wio-Items: AC-1` on a list means each Work's own `AC-1`:
  list Works together only when that is what the record means.
- **Every commit of a stage carries the stage's record.** A stage that takes
  four commits has four records, and only the latest counts. No record says
  that a stage is finished: that is a judgement, and the next gate's result
  records it. A stage that changes no files, such as a review, records itself
  in an empty commit.
- **wio reads every record reachable from `HEAD`.** It does not assume a
  workflow: a squash-merged `main`, the commits of the current branch, and a
  repository without branches are read the same way. A branch that was
  abandoned is not reachable and does not count. Uncommitted work leaves no
  record. Records are a signal, not proof: an item addressed at an
  early stage may be specified, not yet satisfied.
- **The latest record of a stage counts** for whether the stage is current.
  Order is the order of the history, and within one commit the order of the
  paragraphs, and within a list the order of the ids (see
  [What `wio next` proposes](#what-wio-next-proposes)).
- **A stage's item ids are the union of its current run.** Each record names the
  ids its own commit addresses, so an agent writes only what it knows. The ids a
  stage addressed are the union over its records that are newer than the latest
  record of every earlier stage in its pipeline, the same window that decides
  currency. When an earlier stage is redone, the run starts over, and so do its
  ids. A record without `Wio-Items` adds none. The union is shown, never
  judged ([Item ids](#item-ids)).
- **Unknown ids are ignored.** A record of a Work that was deleted refers to
  nothing and does no harm.
- **A revert takes its commit's records back.** `git revert` writes
  `This reverts commit <sha>.` into the revert's message. A reader that finds
  that line drops the records of the commit it names, and a revert of a revert
  restores them. A revert carries no record of its own: it undoes work rather
  than doing any. When reverted work is rolled back by hand instead, nothing
  can tell, and the driver decides.
- **A pull request body shows the records folded.** The commits keep every
  record, and a squash merge keeps only the body, so the body carries what a
  reader needs and no repetition. The fold takes two steps, in this order.
  - For each Work, consecutive records of the same action and stage become one
    record at the later position, with the ids united in order of appearance,
    the later `Wio-Pipeline` when present (otherwise the earlier one), and the
    latest result and judge. This loses nothing a reader uses, because only
    the latest record of a stage counts, and the ids of a stage are read from
    the window of its earlier stages alone, not from `invalidated_by`.
  - Then consecutive records that differ only in the Work (matching action,
    pipeline, stage, items, result and judge) become one list, in
    the order of the history; records with any other difference, including a
    differing or missing `Wio-Pipeline`, stay apart. Only
    neighbors merge, because a record between two others can matter: a child
    delivered again after its parent integrated makes the parent stale
    ([What `wio next` proposes](#what-wio-next-proposes)), and merging the two
    deliveries would move one past that record.

  Records that are not consecutive, such as a stage done again after another,
  stay as they are. The fold is a function of the commits, so running it again
  gives the same body. `wio trailers fold block` emits each trailer on a single
  unwrapped line, and `wio trailers fold body` recognizes wrapped trailing
  record paragraphs under `scan` continuation rules so re-folding strips and
  replaces them without disturbing prose. After a squash merge the folded body
  is the only record of the pull request, so a reader may rely on nothing more
  than the latest record of each Work, action and stage, its ids and the order
  of those records. How many times a stage was recorded is lost; a back-edge is
  not, because it needs a record of another stage between the two.

```text
wio trailers <work>[,<work>...] <action> <stage> [--items ...]
             [--result ...] [--judge ...] [--cite ...]
```

It prints a checked record: each Work exists in the working tree or in `HEAD`,
the item ids are among each listed Work's own item ids, the result is in
the vocabulary and present exactly when the stage is a gate, the stage is in
each Work's actions (a warning, as in `wio context`), and `Wio-Pipeline` is
emitted automatically immediately after `Wio-Action` with the Work's resolved
pipeline whenever the Work declares that action (omitted with the missing-action
warning otherwise). On the command line the
ids are separated by commas alone, and the record separates them with a comma
and a space, in the order given. A list names no Work twice. A Work found only
in `HEAD` is one that the change being committed deletes, so the commit that
retires or abandons a Work still carries its record, and its ids are checked
against `HEAD`'s contract.

Currently the write form takes one Work and refuses a list of Works;
`wio trailers check`, `wio trailers fold` and `wio next` read multi-Work lists.
`wio trailers none` prints `Wio-Work: none` for a commit that belongs to no
Work, and takes no action, stage or option.

With `--result` it also writes the `review` event to the event log, with the
items `--cite` names (such as `--cite architecture.ARC001=fail,AC-2=pass`, or
repeated `--cite` flags), so a
reviewer records everything with one command. For a list of Works, each cited
item id must be one of every Work's own item ids, the event is written once per
Work, and the comparison with the `context` event below runs for each Work. Each
item is checked: a key is an item id when the Work has it, and otherwise it must
be a rule code qualified with its ruleset, `ruleset.CODE`, that the stage
selects, so an item is told from a rule without guessing at the form of an id,
and its result must be in the vocabulary. The **reviewed commit** is worked out
from the history: starting at `HEAD` and following first parents, wio skips the
**pure gate commits** of this gate, those with at least one record, all of which
belong to its action and stage once the lists are expanded (for this Work or for
others, as when one gate approves a parent and its children), and the first
other commit is the artifact. A commit with no record, or only `Wio-Work: none`,
is never pure. A commit that carries this gate's record together with a record
of another action or stage, for example a squash merge that holds a whole pull
request's records, is not skipped: it holds the artifact. So every call of a
gate that takes several commits finds the same commit, and a gate records its
result on each of its commits, because only the latest record counts. The walk
reads records with the configured reader. Review events reach the
[log sink](../src/wio/log/README.md#appending-an-event) after the result passes
the form's checks. An explicit `--reviewed <sha>` override and warnings that
compare the reviewed commit against the gate's starting `context` event remain
planned extensions to this command.

`wio trailers check` reads a commit message or a pull request body. It has two
modes, because a message is checked either when it is written or long after.

- **At commit time, `--require`.** It checks every record as `wio trailers` does
  when it writes one: the Work exists in the index or in `HEAD`, its item ids
  exist, the names are in the config, `Wio-Pipeline` matches the Work's
  resolved pipeline in exact stage set and order (with `HEAD` fallback on
  retirement commits) and names only declared stages, and a result is present
  exactly on gates.
  Failures are errors, because the message is checked against the config it was
  written for. It also fails a message without a record, except a message whose
  subject starts with `Merge`, `Revert`, `Reapply`, `fixup!` or `squash!`, each
  followed by a space: git's own forms for commits that are merged, reverted
  (git writes `Reapply` for a revert of a revert) or squashed into another. An
  `amend!` commit is not exempt, because when it is squashed its message
  replaces the target's message, so it must carry the record the target will end
  up with. A project calls it from a commit-msg hook.
- **Afterwards, without `--require`,** for a pull request body or a range of
  commits in CI. It checks the shape of every record (the keys, the id's form, a
  result's value, the ids of a list, and `Wio-Pipeline` syntax when present),
  tolerates omitted `Wio-Pipeline`, and reports names that the current config
  does not know (including undeclared stages in `Wio-Pipeline`) as **warnings**:
  a record that was valid when it was written
  never fails later because the config changed. A `Wio-` key it does not know,
  such as `Wio-Criteria`, which carried item ids before `Wio-Items` did, is a
  warning too, and the readers ignore its value, so old records still count for
  their Work and stage. It does not check that Works and item ids exist, because
  Works are deleted later and the readers ignore unknown ids. A message without
  a record passes: a pull request whose commits all belong to no Work has none
  in its body.

In both modes, a `Wio-` line that the configured reader cannot see is reported,
as an error at commit time and as a warning afterwards: for `scan`, a `Wio-`
line in a paragraph that is not a record, for example one with a prose line
inside or an unindented continuation after a line that is not a
comma-terminated `Wio-` trailer; for `git`, a record that is not in the
message's last paragraph or one with an unindented continuation line.

### Reading records

How a workflow moves commit messages around decides where records end up. A
squash merge on GitHub, for example, with the repository's default squash
message set to "pull request title and description", replaces the branch's
commit messages with the pull request's body, and when the branch's commits have
co-authors it appends a separate `Co-authored-by` paragraph after it. Git itself
only parses the last paragraph of a message as trailers, so records in the body
are no longer trailers to git.

The reader is therefore a setting:

```toml
[trailers]
reader = "scan"
```

- `scan` (the default) reads every paragraph made of `Key: value` trailers (and
  their valid continuations) in which some key starts with `Wio-`, anywhere in
  the message, outside fenced code blocks and leaving out lines that start with
  `#`. The code blocks are skipped because a message often quotes example
  records, like this document does, and the `#` lines are git's comments, which
  a commit-msg hook still sees before git removes them. `scan` unfolds both
  RFC 822 space- or tab-indented continuations (for any preceding trailer) and
  unindented continuations after comma-terminated `Wio-` lines (matching
  GitHub's 72-column squash-merge wrapping). Continuations strip leading and
  trailing spaces/tabs and join with a single space (or directly when the
  opening value is empty), while preserving the opening trailer's line number
  and raw text for diagnostics. A subsequent `Key: value` line starts a new
  trailer, non-`Wio-` trailers and non-comma-terminated `Wio-` lines never
  absorb unindented lines, and a leading indented line with no preceding
  trailer rejects the paragraph.
- `git` uses git's own trailer parsing (`git log --format=%(trailers)`), for
  workflows that keep records in the last paragraph: rebase merges, merge
  commits, or squash merges with an explicit message. Like
  `git interpret-trailers`, `git` unfolds only RFC 822 space- or tab-indented
  continuations and rejects unindented continuations even after
  comma-terminated `Wio-` lines. Git parses only the last
  paragraph, so a message can hold one record under this reader, and
  `wio trailers check` fails a message with more than one when the reader is
  `git`, because all but the last would be invisible. A list of Works is how a
  message under this reader serves several Works, when their records are the
  same. A folded body usually holds several paragraphs, so it belongs to the
  `scan` reader. Lists have a cost for any reader: each must expand them, and
  `git log --grep` or a trailer filter on the key finds only the first id of
  a list.

`wio trailers` and `wio trailers fold block` always emit single unwrapped
lines; continuation unfolding applies only when reading records (and when
`wio trailers fold body` recognizes wrapped trailing record paragraphs under
`scan` rules).

The two can disagree on edge cases. Git accepts a last paragraph that is only
partly trailers when it contains a trailer git generated itself, and `scan`
requires every line to be one. Reading records from git notes is a possible
third reader, later.

### The Wio home

The directory where wio keeps its private state for one user. It is the one
`$WIO_HOME` names when that is set to a non-empty absolute path, and
`~/.agents/wio` otherwise. A path under the user's own home directory is the
same on Linux and macOS, unlike the XDG directories, which map to other places
on other platforms. An empty `$WIO_HOME` counts as unset and a relative one is
an error, because it would put the state in a different place for each working
directory. Wio creates the directory on the first write and never writes
elsewhere in the user's directories. Only the adapter of the default reads the
user's home directory, and only when `$WIO_HOME` is unset, so a test sets
`$WIO_HOME` and no component needs to know about `HOME`. Today it holds the
event log, and personal workflows may live there later.

A harness may forbid the session to write there. Wio then warns, names the path
and says to add an exception to the harness's configuration so that sessions can
always write to `~/.agents/wio`; setting `$WIO_HOME` to a directory the harness
allows is the other way out.

### The event log

An append-only JSONL log stored in the Wio home, in a
[directory for each clone](../src/wio/log/README.md#where-the-log-is).
The clone's git common directory identifies it across worktrees. The
[append behavior](../src/wio/log/README.md#appending-an-event) governs how
simultaneous sessions can write to the same log. The log holds ids, hashes,
codes, times and the working directory. The configured environment variables
determine which values the sink places in the envelope. The log is personal
to one machine, so the history answers "what was done" for everyone, and the
log answers "what I started". Writing it never
blocks a command, a failure is only a warning, and `WIO_LOG=off` turns it off.
It records two events:

- `context`: a session started a stage, with the Work, action, stage, bundle id,
  size, the code and file hash of each rule it received, the harness, the
  session id, and the 12-character `lock_id` when a valid
  `.agents/wio/wio.lock` is present. For a gate, it also records
  the commit the review starts from, found with the same rule as the reviewed
  commit (skipping the gate's own commits), and whether the working tree had
  uncommitted changes. A second review of the same artifact, after an `unknown`
  or for a second opinion, therefore records the same commit. A second event
  with the same session, Work, action and stage is the bundle being injected
  again, after a compaction or an amendment, not a new stage. Its bundle id says
  whether the context changed.
- `review`: a gate finished, with the Work, action, stage, the reviewed commit,
  the judge, the overall result, and a result for each cited item, a rule code
  (with its file's hash) or an item id (`ARC001=fail`, `AC-2=pass`). What is not
  cited was not judged. `wio trailers --result` writes it, and
  [`wio log review`](../src/wio/log/README.md#recording-a-gate-review-without-commit-records)
  writes it for workflows that keep reviews in the log alone. A
  gate that takes several commits, or a record printed again after a hook
  rejected the commit, writes several `review` events; the latest one for the
  same Work, action, stage, reviewed commit and judge replaces the earlier ones,
  as the latest record does, so an agent's review and a human's of one gate stay
  apart. An event shows what a session recorded, not that a commit exists.

Results come from a vocabulary that the config declares, so a misspelled
result is an error. The vocabulary has at least one result and no duplicate, so
a gate can decide and a result means one thing:

```toml
[gates]
results = ["pass", "fail", "unknown"]
```

The record in the history carries only the overall result. The log keeps the
detail, including the reviewed commit, which a squash merge would remove from
the history. [`wio log show`](../src/wio/log/README.md#showing-recorded-events)
reads this activity from all the files of the clone's log.

The sink reads the
[configured harness variables](../src/wio/log/README.md#harness-session)
from the recording process, and also records every set `WIO_*` variable so
control flags such as `WIO_AUTO` stay visible in the log. A harness session id
can join an event to its transcript for token and cost analysis; session lineage
keeps `parent` (immediate caller) distinct from `root` (top-level conversation)
across [harness config](../src/wio/config/README.md#harnesses) and
[session identification](../src/wio/log/README.md#harness-session). When the
process has no session id, the envelope still carries a time and working
directory for correlating activity.

### The workflow lockfile

An optional `.agents/wio/wio.lock` file snapshots everything `wio context`
compiles project bundles from: `.agents/wio/config.toml`, templates, rules
under `.agents/wio/rules/`, and stage-referenced project skills (excluding
user-level skills), with SHA-256 digests and repo-relative paths
([`wio.lock`](../src/wio/lock/README.md)).

- `wio lock` validates the config and rewrites `.agents/wio/wio.lock`
  deterministically so workflow edits appear in pull request diffs.
- `wio lock check [--json]` renders diagnostics on `stdout` and fails on a
  missing, unreadable, malformed, or drifted lockfile; `wio check` checks the
  lockfile only when present and passes when it is absent.
- `wio context` warns before delivery when the working tree disagrees with
  `.agents/wio/wio.lock` without blocking the session, and records its
  12-character `lock_id` in the `context` event.

## 13. Stage presets: process built on the engine

A **preset** is a named, reusable selection, of one of two kinds. A **stage
preset** is a named, ordered list of stages, and this section is about it. A
**rule preset** selects rules ([Rule presets](#rule-presets)). The two kinds are
named apart, in the config and in the text, because one word for both would
make every mention ambiguous.

The engine ships no built-in stage presets. A stage preset becomes the pipeline
of an action wherever a template or a contract names it, so most contracts
never list stages themselves.

The engine does not care what the stages are. A stage preset is declared in
the config, and a template binds it to an action:

```toml
[stage_presets]
reviewed = ["implement", "implement-review"]
```

```toml
[actions]
deliver = "reviewed"
```

Any stage preset is equally valid: a single `implement` stage, a flow that
starts with high-level acceptance tests in a readable DSL, the typed-boundary
flow of [wio's own workflow](workflow.md#delivery-pipelines), or an
organization-specific procedure with extra approval stages. Stage presets and
rulesets can live in their own repositories and be used or forked by anyone.
Joining stage presets, so that one is built from others, may come later.

A stage preset only names stages and orders them. What a stage produces comes
from its goal or skill. How well it produces it comes from the rules its roots
and its own selection give it.

## 14. What the engine deliberately does not do

- It does not decide when a stage is done, or which action comes next. The
  driver does. `wio next` only proposes.
- It does not store progress or status in contracts.
- It does not run agents. It prepares context for them.
- It does not prescribe a workflow. Splitting, promoting and demoting Works,
  how many roots a leaf has, and who approves a gate are choices of the
  workflow; wio checks the invariants afterwards.
- It does not manage branches, worktrees, merges, publishing or cleanup. Those
  are project conventions. It reads the records that reach `HEAD`, however they
  got there.
- It does not lint Markdown. wio checks its own parts of a file (the metadata
  block, the directives and the sections they require), and the project's own
  tools check the rest.
- It does not assume a language. The typed-boundary stage preset of
  [wio's own workflow](workflow.md) needs a checker that
  can reject a skeleton cheaply (a type checker, architecture tests), but the
  engine itself only needs files, names and text.

## 15. Open points

- Stage-level ordering across the tree. A parent waits for its children,
  and a shared boundary is a leaf of its own, so interleaved stages
  are not needed. Records and the log key on the Work, the action and the stage,
  so they can be added later.
- Path hints for rules inside a root, so a ruleset can say which files of the
  root it is for, for example tests colocated with sources. The preferred shape
  is paths on a root's rule preset:

  ```toml
  rule_presets = [
      "py.recommended",
      { preset = "py.pytest", paths = ["**/*_test.py"] },
  ]
  ```

  It changes only how bundles and `wio rules list --path` show rules, not which
  rules a stage selects.
- A scope check that warns when a change touches files outside the roots of the
  Work its records name.
- Whether `wio contracts new` also avoids ids that appear in the history, so a
  deleted Work's id is never reused with its old records.
- Suppressing a diagnostic, and a stable code on each one, so users can look
  one up or silence it. A diagnostic has a severity, a `where` and a message
  until a suppression is wanted.
- The form of the metadata block (comment or `+++`) as a config setting, with a
  command that rewrites contracts and templates. Templates must keep their
  comments, so the rewrite either swaps only the delimiters or reads with a
  style-preserving parser.
- Importing existing specs that carry no marker: a mode that takes every `.md`
  file with front matter and an `id` as a Work, and configurable id generation.
  An id such as `SPEC-012` is already valid.
- A named file template as the default, `[works] default_template`, for
  defaults that need directives, such as a section every adopted spec must
  have; setting it together with `[works.defaults.actions]` would be an error.
- Moving `shape` from the template's metadata into the config, beside the
  kinds.
- `wio contracts adopt <file>...`, which adds the marker and a generated id to
  an existing file, so marking a spec takes one command.
- Generated integrations with workflows such as Kiro: `wio init` would detect
  them and write config for them, never code paths in the engine.
- A third hierarchy mode, exclusive like the other two and never mixed with
  `nesting`, in which a `parent` id field gives the hierarchy and directories
  mean nothing. Some tools' front matter already has a `parent` key, such as
  MADR's for Jekyll navigation, so such a field must not collide with it.
- A config default for the path that `wio contracts new` writes, such as
  `[works] new_path = "{slug}/spec.md"`, whose key and placeholder are
  provisional, so that people and agents need not pass `--path` each time.
- Sibling splits and the joining of stage presets. A sibling split has no
  channel for shared constraints; passing inheritable sections along
  `depends_on` could close that.
- Tracing a parent's items to the child items that establish them. The proposed
  design is under [Tracking items](#tracking-items-planned), and the shape of
  its `[tracks]` table is open. Tracing a parent's constraints is not covered.
- Giving a Work that designs a shared boundary the contracts of its sibling
  Works as context. For now a stage goal or a skill asks the agent to read them.
- A directive by which a template asks for coverage of its items, such as that
  every item of a section is cited by some stage's records before a gate. Today
  wio only checks that cited ids exist ([Item ids](#item-ids)), and records
  already hold what such a check would read, so adding it later breaks nothing.
- Recipes for harness hooks that inject the bundle again after compaction.
- Lockfile follow-ons: recording where a copied ruleset came from in
  `.agents/wio/wio.lock`, and using `wio.lock` as the unit of comparison for a
  separate evaluation harness.
- Personal workflows: a user's own `~/.agents/wio` providing a workflow for a
  repository, in two cases with different problems.
  - **Inside a repository that uses wio.** A team member layers their own
    rulesets, stages, stage or rule presets, or templates over the project's
    config. Personal rule presets for the project's roots are the easy start,
    because rulesets are already data and leave no trace in shared history.
    Personal stages are harder: their records name stages teammates' configs do
    not know, and a personal pipeline can skip the team's gates. Open questions:
    precedence and name clashes between the user's and the project's config;
    whether a project can forbid overlays, or allow personal rules but not
    personal stages; and making an overlay visible in the bundle header and in
    the lock id, so that the same lock id still means the same workflow.
  - **In a repository that does not use wio.** Contracts cannot live in its tree
    and `Wio-*` trailers cannot go into a history the team did not agree to, so
    contracts live in the user's directory, such as
    `~/.agents/wio/projects/<repo>/works/`, keyed by the repository's identity
    as the event log is, and progress lives somewhere personal, such as the
    event log or git notes in a local ref. "The working tree stores contracts,
    the history stores progress" becomes "the user's directory stores contracts,
    local notes store progress": coherent for one person, not shared. Open
    questions: where personal Works and progress live, how the repository is
    identified, and how personal Works move into the project, as its first
    contracts, when the team adopts wio.
- Making an unknown metadata key an error when it is a near miss of a known key,
  within a small edit distance, while other unknown keys stay warnings.
- The environment variables that harnesses set for their temp directory, to
  check before `$TMPDIR`: verify them in the documentation of Claude Code,
  Codex, pi, opencode and Hermes.
- Finer-grained invalidation in `wio next`: today any record of an action
  listed in `invalidated_by` (including a gate record, such as a second opinion
  on a defined contract) makes downstream actions stale even when the contract
  did not change.
- Downward staleness propagation in `wio next`: `invalidated_by` flows
  staleness up the tree through `@descendants:` and along `depends_on` through
  `@dependencies:`, not down from an amended parent to its descendants even
  though inherited sections flow down.
- Installing or updating packaged skills in an already-initialized repository
  (`wio init` scaffolds the four repo-agnostic starter skills into new
  repositories only and refuses to overwrite existing files).
- The exact built-in list of harness skill directories wio searches: today wio
  searches `.agents/skills` and `.claude/skills` by default (after
  `[skills] paths`), and expanding the built-in list requires checking each
  harness's documentation.
