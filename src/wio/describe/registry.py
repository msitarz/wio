# SPDX-License-Identifier: Apache-2.0
"""Code-derived registry of engine and subcommand descriptions."""

import builtins
import dataclasses
import importlib.metadata
import types
import typing
from functools import cache
from typing import TYPE_CHECKING

from wio.describe.models import (
    CommandDescription,
    CommandForm,
    CommandSummary,
    Concept,
    EngineDescription,
    ExitCode,
    ReferenceEntry,
    ReferenceTable,
    WorkflowStep,
)
from wio.describe.schema_references import schema_references
from wio.errors import WioError
from wio.formats.directives import COMBINING, DIRECTIVES
from wio.models.config import Config

if TYPE_CHECKING:
    from collections.abc import Sequence

_DISTRIBUTION = "work-it-out"

_ENGINE_SUMMARY = (
    "Configurable, stage-gated workflow engine for AI agents, with contracts, "
    "templates, rules and git-trailer audit records."
)

_EXIT_CODES: tuple[ExitCode, ...] = (
    ExitCode(0, "Success, including `--help` and `--version`."),
    ExitCode(1, "A check ran and reported one or more error diagnostics."),
    ExitCode(
        2,
        "Usage error or `WioError`: invalid arguments, missing config, or a "
        "condition the user must fix.",
    ),
    ExitCode(
        70,
        "Internal software error (unexpected exception or invalid exit code).",
    ),
)

_CONCEPTS: tuple[Concept, ...] = (
    Concept("Work", "A deliverable unit tracked by a contract with a 6-character id."),
    Concept(
        "Contract",
        "Markdown file under `[works] dir` stating intent, criteria and constraints.",
    ),
    Concept(
        "Template",
        "Markdown blueprint with `<!-- wio: ... -->` section directives.",
    ),
    Concept(
        "Action",
        "A project-configured lifecycle operation in `[actions]`; "
        "no actions are built in.",
    ),
    Concept(
        "Stage",
        "A step in an action pipeline. Gates (`gate = true`) record a "
        'result and may require `session = "fresh"`. A `judge = "human"` gate '
        'disallows `goal`, `skill`, and `session = "fresh"`; an unconfirmed '
        "human gate may be bypassed with `WIO_AUTO`.",
    ),
    Concept("Root", "Named repository area that selects applicable rulesets."),
    Concept("Rule", "Scoped coding or writing guideline delivered with stage context."),
    Concept(
        "Trailer",
        "`Wio-*` git commit trailer recording work, action, pipeline, stage "
        "and gate results.",
    ),
)

_WORKFLOW: tuple[WorkflowStep, ...] = (
    WorkflowStep(
        "Bootstrap",
        "`wio init` writes minimal valid `.agents/wio/config.toml` "
        "with `[works.defaults.actions]` and the four starter skills under "
        "`.agents/skills/` (`--no-skills` skips skills; "
        "`--skills-symlink-claude` or an active `claude-code` harness adds "
        "`.claude/skills/` relative symlinks), allowing template-less Works via "
        "`wio contracts new`. Add templates, rulesets (and rules with "
        "`wio rules new`), roots, and "
        "`.agents/wio/wio.lock` with `wio lock` incrementally, and validate "
        "them together with `wio check`. Run `wio "
        "describe <command> [--json]` for a command's forms, invariants, and "
        "authoring references; pass `--example` to `wio describe [<command>]` "
        "for complete, valid examples (harness output above 4096 bytes by "
        "default writes to `$TMPDIR/wio/describe/`, prints only the path on "
        "stdout, and emits a one-line `note:` on stderr with byte count, path, "
        "and `--inline`; bare or explicit `--output` omit the note; pass "
        "`--inline` to print directly). `wio describe config` "
        "lists every `WIO_*` environment control (`WIO_AUTO`, `WIO_HOME`, "
        "`WIO_LOG`, `WIO_PREFER_HARNESS`).",
    ),
    WorkflowStep(
        "Runtime loop",
        "Run `wio next`, then `wio context <work> <action> "
        "<stage>` (oversized harness bundles above 4096 bytes by default "
        "write to a temporary file, print only the path on stdout, and emit a "
        "one-line `note:` on stderr with byte count, path, and `--inline`; "
        "bare or explicit `--output` omit the note; pass `--inline` to print "
        "directly), perform the work, run `wio trailers <work> <action> "
        "<stage> ...`, commit with those trailers in one paragraph (for "
        "example, `git commit -F commit-msg.txt` or a single `-m`, not one "
        "`-m` per trailer line), and run `wio next` again. "
        "Use `wio trailers none` outside a Work and `wio trailers fold` for "
        "squash-merge pull requests.",
    ),
    WorkflowStep(
        "State boundaries",
        "Work contracts are static specs in git; progress "
        "is in `Wio-*` git commit trailers read by `wio next`. Retire a "
        "completed Work by deleting its contract file with `git rm` and "
        "committing with `Wio-Work: none`; its `Wio-*` records stay in git "
        "history. The per-clone JSONL event log is outside the repo under "
        "`$WIO_HOME/log/` (`~/.agents/wio/log/` by default) and always "
        "records set `WIO_*` environment variables.",
    ),
    WorkflowStep(
        "Gates and reviews",
        "`wio trailers <work> <action> <stage> --result "
        "<r>` prints commit trailers and records a clone log review event; "
        "once committed it advances `wio next`. When a gate review makes no "
        "file edits, commit its trailers with `git commit --allow-empty`. "
        "`wio log review` only records a clone log event: it prints no "
        "trailers and does not advance `wio next`. "
        '`WIO_AUTO` bypasses unconfirmed `judge = "human"` gates without forging '
        "`Wio-Judge: human` commits; agent-judged gates and explicit non-`pass` "
        "records remain enforced.",
    ),
)

_COMMANDS: dict[str, CommandDescription] = {
    "check": CommandDescription(
        name="check",
        summary="Validate config, templates, contracts, rules, and lockfile.",
        forms=(
            CommandForm(
                "wio check [<topic> ...] [--json]",
                (
                    "Validate all check topics (config, templates, contracts, "
                    "rules, lock), or a subset of topics, in one pass."
                ),
            ),
        ),
        invariants=(
            "Loads `.agents/wio/config.toml` once per invocation.",
            (
                "Duplicate `<topic>` arguments deduplicate in canonical order "
                "(`config`, `templates`, `contracts`, `rules`, `lock`); unknown "
                "topics exit 2."
            ),
            (
                "Exits 0 when no error diagnostic is emitted (including absent "
                "`.agents/wio/wio.lock`), 1 on error diagnostics, and 2 when the "
                "repository or config file is missing or unreadable."
            ),
            (
                "Invalid `.agents/wio/config.toml` emits config diagnostics on "
                "stdout and exits 1 without running downstream checks."
            ),
            (
                "Aggregates diagnostics across selected topics without "
                "short-circuiting, sorted by single-path locations first, "
                "natural path order (numeric segments by value), severity "
                "(error, warning, note), then message."
            ),
            (
                "Text output prints `All checks pass.` when empty or one "
                "diagnostic per line (with no `wio describe` footer); `--json` "
                "emits a JSON array (`[]` when empty) of `severity`, `where`, "
                "and `message` objects."
            ),
        ),
    ),
    "config": CommandDescription(
        name="config",
        summary="Show the project's settings and where each one comes from.",
        forms=(
            CommandForm(
                "wio config list [--json]",
                "List every setting with its source.",
            ),
            CommandForm(
                "wio config show [<key.path>] [--json]",
                "Show a setting or table in full with its source and description.",
            ),
            CommandForm(
                "wio config check [--json]",
                "Validate `.agents/wio/config.toml` and report diagnostics.",
            ),
        ),
        invariants=(
            (
                "Every setting resolves from `.agents/wio/config.toml` or its "
                "built-in default."
            ),
            (
                "`check` prints `The config passes.` (or `[]` with `--json`) "
                "when clean, appends a `wio describe config` footer in text "
                "mode for unknown-key diagnostics, and exits 1 on error "
                "diagnostics or 2 when no config file exists."
            ),
        ),
    ),
    "context": CommandDescription(
        name="context",
        summary="Print what an agent session reads for a stage of a Work.",
        forms=(
            CommandForm(
                "wio context <work> <action> <stage> [--output [<path>] | --inline]",
                (
                    "Compile the contract, stage goal, skill and applicable rules "
                    "into a bundle. Bare `--output` writes a temporary file and prints "
                    "its path; `--output <path>` writes to that path; `--inline` "
                    "writes directly to stdout."
                ),
            ),
        ),
        invariants=(
            "This command has no `--json` flag.",
            "Resolves inherited sections from ancestor contracts automatically.",
            "Selects rulesets matching the Work's roots and the stage's rule filter.",
            (
                "Delivers stage `goal` text, `SKILL.md` guidance for `skill` stages, "
                'or human-approval guidance for `judge = "human"` stages.'
            ),
            (
                "Resolves header `session` for the active harness via "
                "`stages.<name>.harnesses.<name>` and never emits `next_metadata` "
                "in the bundle."
            ),
            (
                "Checks `.agents/wio/wio.lock` non-blockingly: drift warnings go to "
                "stderr and do not prevent exit 0."
            ),
            (
                'When `WIO_AUTO` is enabled, `judge = "human"` stage guidance '
                "reflects active bypass; invalid `WIO_AUTO` values fail with exit 2."
            ),
            (
                "Records a context event to the clone log after delivery succeeds "
                "when writable; never fails on log errors."
            ),
            (
                "In a harness session, rendered UTF-8 output exceeding the "
                "effective threshold (`bundle.harnesses.<name>.size_threshold`, "
                "then `bundle.size_threshold`, defaulting to `4096` bytes; "
                "resolved via `WIO_PREFER_HARNESS` / `prefer_harness` or "
                "the minimum across ambiguous matches) writes to "
                "`$TMPDIR/wio/<repo_key>/<bundle.id>.md`, prints only its "
                "path on stdout, and emits a one-line `note:` on stderr "
                "reporting the byte count, path, and `--inline` unless "
                "`--inline` or `--output` is passed (bare or explicit "
                "`--output` omit the note); human callers and outputs "
                "`<= threshold` stay inline."
            ),
            (
                "`--output` and `--inline` are mutually exclusive; "
                '`--output ""`, combining `--output` and `--inline`, or '
                "write/`$TMPDIR` failures exit 2 without writing stdout or "
                "recording a context event."
            ),
            (
                "Bundle body-size warnings emit on stderr only for inline "
                "delivery above a configured `size_threshold`, never for file "
                "delivery."
            ),
        ),
    ),
    "contracts": CommandDescription(
        name="contracts",
        summary="Create, list, check and show the Work contracts of the project.",
        forms=(
            CommandForm(
                (
                    "wio contracts new [<kind>] [--template <name>] "
                    "[--title <text>] [--slug <slug>] [--path <path>] "
                    "[--parent <id>] [--root <name>]... [--json]"
                ),
                (
                    "Create a new contract with a fresh id. At least one of `--title`, "
                    "`--slug`, or `--path` is required. `--title` may accompany "
                    "`--slug` or `--path`; `--path` excludes `--slug` and, under "
                    "nesting, `--parent`. `--parent` applies under nesting."
                ),
            ),
            CommandForm(
                "wio contracts list [--json]",
                (
                    "List all contracts in tree order with their ids, templates "
                    "and dependencies."
                ),
            ),
            CommandForm(
                "wio contracts show <id-or-path> [--json]",
                (
                    "Show a contract's facts, actions, dependents and resolved "
                    "view with inherited sections."
                ),
            ),
            CommandForm(
                "wio contracts skeleton <template> --work <id> [--keep <key>]...",
                "Print a template skeleton pre-populated for an existing Work.",
            ),
            CommandForm(
                "wio contracts check [--json]",
                (
                    "Validate all contracts against their templates, ids and "
                    "dependency graph."
                ),
            ),
        ),
        invariants=(
            (
                "Contracts never store status fields; progress lives in git "
                "commit trailers."
            ),
            (
                "`check` validates the whole tree for duplicate ids, cycles and "
                "broken dependencies; it prints `The contracts pass.` (or `[]` "
                "with `--json`) when clean and appends a "
                "`wio describe contracts` footer in text mode for unknown-key "
                "diagnostics."
            ),
            (
                "Retire a completed Work by removing its contract file with "
                "`git rm` and committing with `Wio-Work: none`; its `Wio-*` "
                "records stay in git history."
            ),
            (
                "Retired `depends_on` ids pass `check` when effective `Wio-*` "
                "records at `HEAD` (and any configured `completion_ref`) satisfy "
                "each required `@dependencies:<action>` action under the "
                "`Wio-Pipeline` recorded on its latest fresh effective record "
                "(rather than current template candidates)."
            ),
            (
                "Work ids are 6 characters from the 32-character alphabet "
                "`0123456789abcdefghjkmnpqrstvwxyz` (excluding `i`, `l`, `o`, "
                "`u`), collision-checked against existing Works on creation."
            ),
            (
                "Section `pattern=` directives extract item ids referenced by "
                "`Wio-Items` (`wio trailers --items`) and `--cite`."
            ),
        ),
    ),
    "describe": CommandDescription(
        name="describe",
        summary="Describe the wio engine or one subcommand offline.",
        forms=(
            CommandForm(
                "wio describe [--example] [--json] [--output [<path>] | --inline]",
                "Show version, exit codes, core concepts and registered subcommands.",
            ),
            CommandForm(
                (
                    "wio describe <command> [--example] [--json] "
                    "[--output [<path>] | --inline]"
                ),
                (
                    "Show one subcommand's forms, invariants and code-derived "
                    "reference data."
                ),
            ),
        ),
        invariants=(
            "Runs offline without a git repository or `.agents/wio/config.toml`.",
            "Produces deterministic output with no timestamps.",
            (
                "`--example` appends deterministic examples (`File: <path>` "
                "fenced blocks in text; `examples` list in `--json`, omitted "
                "otherwise)."
            ),
            (
                "In a harness session, rendered UTF-8 output exceeding the "
                "effective threshold (`bundle.harnesses.<name>.size_threshold`, "
                "then `bundle.size_threshold`, defaulting to `4096` bytes when "
                "unset, outside a repo, or on broken config; resolved via "
                "`WIO_PREFER_HARNESS` / `prefer_harness` or the minimum "
                "across ambiguous matches) writes under `$TMPDIR/wio/describe/`, "
                "prints only its path on stdout, and emits a one-line `note:` "
                "on stderr reporting the byte count, path, and `--inline` "
                "(bare or explicit `--output` omit the note); human callers "
                "and outputs `<= threshold` stay inline."
            ),
            (
                "`--output` and `--inline` are mutually exclusive; bare "
                "`--output` writes a temp file, `--output <path>` writes to "
                '`<path>`, `--output ""` or combining `--output` and '
                "`--inline` exits 2, and unwritable paths exit 2 without "
                "writing stdout."
            ),
            "Never writes clone log events.",
        ),
    ),
    "init": CommandDescription(
        name="init",
        summary=(
            "Initialize .agents/wio/config.toml and starter skills in the repository."
        ),
        forms=(
            CommandForm(
                "wio init [--no-skills | --skills-symlink-claude]",
                (
                    "Write a minimal `.agents/wio/config.toml` declaring "
                    "`deliver` (`implement`, `review`) and "
                    "`[works.defaults.actions]`, plus the four repo-agnostic "
                    "starter skills under `.agents/skills/` by default. Pass "
                    "`--no-skills` for config-only initialization, or "
                    "`--skills-symlink-claude` to add relative symlinks under "
                    "`.claude/skills/` (automatic under an active "
                    "`claude-code` harness)."
                ),
            ),
        ),
        invariants=(
            (
                "Never overwrites an existing file, directory, valid symlink, "
                "or broken symlink at any planned target "
                "(`.agents/wio/config.toml`, `.agents/skills/<name>`, or "
                "enabled `.claude/skills/<name>`) or non-directory parent path "
                "(`.agents`, `.agents/wio`, `.agents/skills`, or enabled "
                "`.claude`, `.claude/skills`), failing with exit 2 before "
                "writing anything."
            ),
            "This command has no `--json` flag.",
            (
                "By default writes `.agents/wio/config.toml` with "
                "`[works.defaults.actions]` and the four starter skills "
                "(`wio-analyse`, `wio-define-meta`, `wio-guide`, "
                "`wio-workflow-tune`) at `.agents/skills/<name>/SKILL.md` in "
                "sorted order; `--no-skills` writes only "
                "`.agents/wio/config.toml` and suppresses Claude symlinks."
            ),
            (
                "When skills are enabled and either `--skills-symlink-claude` "
                "is passed or shared harness resolution selects `claude-code` "
                "(honoring `WIO_PREFER_HARNESS`), creates relative symlinks "
                "`.claude/skills/<name> -> ../../.agents/skills/<name>` while "
                "preserving unrelated `.claude/skills/` entries; `--no-skills` "
                "and `--skills-symlink-claude` are mutually exclusive."
            ),
            (
                "When symlinking is disabled, `.claude/` conflicts do not "
                "block initialization."
            ),
            "Deterministic UTF-8 text with LF line endings and no timestamps.",
            (
                "Exits 2 without creating `.agents/` or `.claude/` outside a git "
                "repository."
            ),
        ),
    ),
    "lock": CommandDescription(
        name="lock",
        summary="Write or check the workflow lockfile (.agents/wio/wio.lock).",
        forms=(
            CommandForm(
                "wio lock",
                (
                    "Snapshot config, templates, rules, and referenced project "
                    "skills into `.agents/wio/wio.lock`."
                ),
            ),
            CommandForm(
                "wio lock check [--json]",
                (
                    "Compare `.agents/wio/wio.lock` against the working tree "
                    "and emit diagnostics on stdout."
                ),
            ),
        ),
        invariants=(
            (
                "`wio lock` (write) has no `--json` flag; `wio lock check` "
                "supports `--json`."
            ),
            "Deterministic version-1 TOML with sorted entries and LF line endings.",
            "`wio lock` never writes `.agents/wio/wio.lock` when config is invalid.",
            (
                "`wio lock check` renders `Diagnostic` output on stdout via "
                "`render_check` (`The lockfile passes.` or `[]` when clean, "
                "empty stderr), exits 0 when synced, exits 1 on drift or a "
                "missing, unreadable, or malformed lockfile, and exits 2 on "
                "invalid config; `wio check` passes when the lockfile is "
                "absent and `wio context` checks it non-blockingly."
            ),
        ),
    ),
    "log": CommandDescription(
        name="log",
        summary="Show events and record reviews.",
        forms=(
            CommandForm(
                "wio log show [<work>] [--json]",
                "Show recorded stage context and gate review events.",
            ),
            CommandForm(
                (
                    "wio log review <work> <action> <stage> --result <r> "
                    "[--judge <j>] [--cite <KEY=RESULT>]... [--json]"
                ),
                "Record a gate review result in the clone event log.",
            ),
        ),
        invariants=(
            (
                "Events are stored per clone outside the repo under `$WIO_HOME/log/` "
                "(`~/.agents/wio/log/` by default)."
            ),
            (
                "Set `WIO_*` environment variables are always recorded in event "
                "envelopes regardless of `log.record_env_vars`."
            ),
            (
                "Event envelopes resolve `parent` and `root` independently (both "
                "keep a shared value distinct from `session`): each is omitted "
                "when unset or equal to `session`, while raw configured variables "
                "stay in `ids`."
            ),
            "`review` validates the work, action, stage and result before recording.",
            (
                "`log review` auto-resolves the reviewed commit from git history; it "
                "prints no commit trailers and does not advance `wio next`."
            ),
            (
                "`log show` retains the latest review per judge and reviewed "
                "commit for each work, action, and stage."
            ),
            (
                "`log show --json` emits `session` keys `harness`, `session`, "
                "`parent`, `root`, and `matches` (`null` when absent); text output "
                'appends `(parent "<p>", root "<r>")`, `(parent "<p>")`, or '
                '`(root "<r>")` to resolved session labels.'
            ),
        ),
    ),
    "next": CommandDescription(
        name="next",
        summary="Advise the next action and stage for active Works.",
        forms=(
            CommandForm(
                "wio next [<work>] [--json]",
                (
                    "List ready Works, publication-blocked Works, and available "
                    "action epilogs, or inspect one Work's ready, blocked, or "
                    "done state. Ready stages include a context command and "
                    "applicable action guidance."
                ),
            ),
        ),
        invariants=(
            "Read-only: never writes to the working tree, git repository, or log.",
            (
                "Reads progress only from git commit `Wio-*` trailers, never the "
                "working tree or event log."
            ),
            (
                "A non-`pass` gate result proposes redoing the preceding stage, or "
                "retrying the gate itself if it is the first stage."
            ),
            (
                'A `judge = "human"` gate requires `Wio-Judge: human` with '
                "`Wio-Result: pass` to advance unless bypassed while unconfirmed."
            ),
            "Skips `on_demand` actions unless already started in git history.",
            (
                "Ignores `Wio-*` records from reverted commits "
                "(restoring revert-of-revert)."
            ),
            (
                'Setting `WIO_AUTO` bypasses unconfirmed `judge = "human"` gates '
                "without bypassing agent-judged gates or explicit non-`pass` records."
            ),
            (
                "When an action configures `completion_ref`, dependent and "
                "terminal steps stay `blocked` with `completion_blockers` until "
                "both `HEAD` and that ref's first-parent history corroborate the "
                "same consumed stage records."
            ),
            (
                "Orders regular actions by `after` (ties alphabetically), blocks "
                "when `after` targets including `@dependencies:<action>` are "
                "incomplete, and invalidates older records up to the latest "
                "record matching `invalidated_by`."
            ),
            (
                "Resolves pipelines from contract `[actions]`, template "
                "`[actions]`, or `works.defaults.actions` with `stage_presets` "
                "expansion."
            ),
            (
                "Resolves ready-stage `session` and `next_metadata` for the "
                "active harness (`stages.<name>.harnesses.<name>`, "
                "`WIO_PREFER_HARNESS` / `prefer_harness`, falling back to "
                'stage defaults when unmatched or ambiguous; `""` clears '
                "`next_metadata` to omitted) without emitting a `harness` key."
            ),
            "Deterministic text and single-line JSON output with no timestamps.",
        ),
    ),
    "rules": CommandDescription(
        name="rules",
        summary="Create, list, check and show the rules of the project.",
        forms=(
            CommandForm(
                (
                    "wio rules list [--root <name> | --path <file> | --work <id>] "
                    "[--stage <name>] [--not-selected] [--explain] [--json] "
                    "[<reference> ...]"
                ),
                "List rules; `--root`, `--path`, and `--work` are mutually exclusive.",
            ),
            CommandForm(
                "wio rules show <rule-id> [--json]",
                "Show the full text and metadata of one rule.",
            ),
            CommandForm(
                "wio rules check [--json]",
                "Validate all ruleset files and report diagnostics.",
            ),
            CommandForm(
                (
                    "wio rules new <ruleset> <family> --name <name> "
                    "[--description <text>] [--json]"
                ),
                "Create the next rule of a family in a ruleset.",
            ),
        ),
        invariants=(
            "Rules are grouped into rulesets and selected by root or file path.",
            "Rule ids follow `<ruleset>.<CODE>` and must be unique.",
            (
                "`check` prints `The rules pass.` (or `[]` with `--json`) when "
                "clean and appends a `wio describe rules` footer in text mode "
                "for unknown-key diagnostics."
            ),
        ),
    ),
    "templates": CommandDescription(
        name="templates",
        summary="List, show, check and explain the project's templates.",
        forms=(
            CommandForm(
                "wio templates list [--kind <kind>] [--json]",
                "List available contract templates grouped by kind.",
            ),
            CommandForm(
                "wio templates show <name>",
                "Print a template prepared as a contract skeleton.",
            ),
            CommandForm(
                "wio templates check [--json]",
                "Validate all templates under `[templates] dir`.",
            ),
            CommandForm(
                "wio templates directives [--json]",
                "Print the `<!-- wio: ... -->` heading directive grammar.",
            ),
        ),
        invariants=(
            (
                "Directives appear in one `<!-- wio: ... -->` comment at the "
                "end of a heading."
            ),
            "Supported directives are listed in the Template directives table below.",
            (
                "`check` prints `The templates pass.` (or `[]` with `--json`) "
                "when clean and appends a `wio describe templates` footer in "
                "text mode for unknown-key diagnostics."
            ),
        ),
    ),
    "trailers": CommandDescription(
        name="trailers",
        summary="Print, check and fold the Wio records of commits.",
        forms=(
            CommandForm(
                (
                    "wio trailers <work> <action> <stage> [--items <ids>] "
                    "[--result <r>] [--judge <j>] [--cite <KEY=RESULT>]..."
                ),
                "Print `Wio-*` trailers for a commit message.",
            ),
            CommandForm(
                "wio trailers none",
                "Print the `Wio-Work: none` record for a commit outside any Work.",
            ),
            CommandForm(
                "wio trailers check [--require] [--ref-range <range>] [<path>]",
                (
                    "Validate trailers; `<path>` defaults to stdin (`-`). "
                    "`--ref-range` excludes both `--require` and `<path>`."
                ),
            ),
            CommandForm(
                "wio trailers fold block <range>",
                "Fold records across a commit range into a block.",
            ),
            CommandForm(
                "wio trailers fold body <range>",
                "Fold records across a commit range into a pull request body.",
            ),
        ),
        invariants=(
            (
                "Every commit carries `Wio-*` trailers (`Wio-Work: none` "
                "outside a Work); no `--json` flag."
            ),
            (
                "Writes `Wio-Pipeline` immediately after `Wio-Action` "
                "(omitted without the action, forbidden on `Wio-Work: none`)."
            ),
            (
                "`--result` is required on gates and forbidden on non-gates. "
                "`--judge` (`human` | `agent`) defaults to `agent` with "
                "`--result` and is refused without it."
            ),
            (
                "`--result` logs a review event per call (capture once before "
                "commit) for the first commit from `HEAD` down not solely "
                "this gate's records. `--cite` (comma-separated or repeated "
                "`KEY=RESULT`) requires `--result` and emits no `Wio-Cite:` "
                "trailer. No edits? Use `git commit --allow-empty`."
            ),
            (
                "`check --require` exempts `Merge `, `Revert `, `Reapply `, "
                "`fixup! `, and `squash! `. check --require fails on missing "
                "records, missing or mismatched `Wio-Pipeline`, unknown names, "
                "or bad `Wio-` lines; plain check warns on unknown config names "
                "(and allows omitted `Wio-Pipeline`). Diagnostics go to stderr; "
                "stdout is empty (exit 0)."
            ),
            (
                "wio trailers <work> accepts one Work id and refuses "
                "comma-separated lists; folded/hand-authored records read "
                "`Wio-Work: id1, id2`."
            ),
            (
                "fold block <range> prints folded paragraphs; fold body "
                "<range> reads a pull request body on stdin and appends the "
                "folded block (stripping trailing record paragraphs, including "
                "wrapped ones under `scan` rules). Folding preserves "
                "`Wio-Pipeline` (keeping the latest on consecutive merges) and "
                "merges adjacent Works only when their `Wio-Pipeline` values "
                "match."
            ),
            (
                "The `scan` reader unfolds both indented RFC 822 continuations "
                "and unindented continuations after comma-terminated `Wio-*` "
                "lines; the `git` reader unfolds only indented continuations. "
                "`wio trailers` emits single unwrapped lines."
            ),
            (
                "`--items` takes comma-separated ids with optional whitespace "
                "around commas (matching `pattern=`) and writes `AC-1, AC-2`."
            ),
            (
                "Pass the whole trailer block as one commit paragraph "
                "(`-F commit-msg.txt` or single `-m`), not one `-m` per line."
            ),
        ),
    ),
}


def registered_commands() -> tuple[str, ...]:
    """Return the sorted names of all commands in the descriptor registry.

    Returns:
        Sorted tuple of command names.
    """
    return tuple(sorted(_COMMANDS))


def describe_engine(commands: Sequence[str] | None = None) -> EngineDescription:
    """Build the top-level description of the `wio` engine.

    The only filesystem input is the installed distribution metadata for
    the engine version. The description is deterministic and independent
    of project files, Git, and the network.

    Args:
        commands: Optional sequence of command names to include. When omitted,
            every command in the descriptor registry is included.

    Returns:
        The immutable `EngineDescription` for the installed `wio` package.

    Raises:
        WioError: If `commands` contains a name that is not registered.
    """
    names = registered_commands() if commands is None else tuple(sorted(commands))
    summaries = tuple(
        CommandSummary(name=name, summary=_lookup(name).summary) for name in names
    )
    return EngineDescription(
        version=importlib.metadata.version(_DISTRIBUTION),
        summary=_ENGINE_SUMMARY,
        exit_codes=_EXIT_CODES,
        concepts=_CONCEPTS,
        commands=summaries,
        workflow=_WORKFLOW,
    )


def describe_command(name: str) -> CommandDescription:
    """Build the detailed description of one `wio` subcommand.

    Combines concise per-command semantics with code-derived reference tables
    (config schema keys for `config`, directive grammar for `templates`).

    Args:
        name: Subcommand name to describe.

    Returns:
        The immutable `CommandDescription` for `name`.

    Raises:
        WioError: If `name` is not a registered command; the message lists all
            valid command names.
    """
    base = _lookup(name)
    match name:
        case "config":
            return dataclasses.replace(
                base, references=(_config_reference(), *schema_references(name))
            )
        case "templates":
            return dataclasses.replace(
                base, references=(_directives_reference(), *schema_references(name))
            )
        case "contracts" | "describe" | "next" | "rules" | "trailers":
            return dataclasses.replace(base, references=schema_references(name))
        case _:
            return base


def _lookup(name: str) -> CommandDescription:
    """Return the base descriptor for `name` or raise `WioError`."""
    description = _COMMANDS.get(name)
    if description is None:
        valid = ", ".join(registered_commands())
        message = f"unknown command {name!r}; valid commands are: {valid}"
        raise WioError(message)
    return description


@cache
def _config_reference() -> ReferenceTable:
    """Derive the config key reference table from `wio.models.config.Config`."""
    entries = tuple(_collect_config_entries(Config, ""))
    return ReferenceTable(title="Config schema keys", entries=entries)


def _collect_config_entries(cls: type, prefix: str) -> list[ReferenceEntry]:
    """Walk a config dataclass and collect leaf and open-table key entries."""
    hints = typing.get_type_hints(cls)
    entries: list[ReferenceEntry] = []
    for field in dataclasses.fields(cls):
        path = f"{prefix}.{field.name}".lstrip(".")
        hint = _unwrap_alias(hints[field.name])
        description = str(field.metadata["description"])
        entries.extend(_field_entries(path, hint, description))
    return entries


def _field_entries(path: str, hint: object, description: str) -> list[ReferenceEntry]:
    """Build reference entries for one config dataclass field."""
    if dataclasses.is_dataclass(hint) and isinstance(hint, type):
        return _collect_config_entries(hint, path)
    if typing.get_origin(hint) is builtins.frozendict:
        return _open_table_entries(path, hint, description)
    return [ReferenceEntry(path, _format_hint(hint), description)]


def _open_table_entries(
    path: str, hint: object, description: str
) -> list[ReferenceEntry]:
    """Build reference entries for a `frozendict` open table and its member fields."""
    value_type = _unwrap_alias(typing.get_args(hint)[1])
    value = (
        "table"
        if dataclasses.is_dataclass(value_type)
        else f"table[str, {_format_hint(value_type)}]"
    )
    entries = [ReferenceEntry(path, value, description)]
    if dataclasses.is_dataclass(value_type) and isinstance(value_type, type):
        entries.extend(_collect_config_entries(value_type, f"{path}.<name>"))
    return entries


def _unwrap_alias(hint: object) -> object:
    """Resolve a PEP 695 `type` alias to its underlying annotation."""
    return hint.__value__ if isinstance(hint, typing.TypeAliasType) else hint


def _format_union(args: tuple[object, ...]) -> str:
    """Format a union annotation, omitting `NoneType`."""
    parts = [_format_hint(_unwrap_alias(a)) for a in args if a is not type(None)]
    return " | ".join(parts)


def _format_hint(hint: object) -> str:
    """Format a config field type annotation concisely."""
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)
    match origin:
        case types.UnionType:
            return _format_union(args)
        case typing.Literal:
            return " | ".join(str(a) for a in args)
        case builtins.tuple:
            return "list[str]"
        case _:
            return hint.__name__ if isinstance(hint, type) else str(hint)


@cache
def _directives_reference() -> ReferenceTable:
    """Derive the template directive reference table from `wio.formats.directives`."""
    entries = tuple(
        ReferenceEntry(key=spec.name, value=spec.syntax, description=spec.meaning)
        for spec in (*DIRECTIVES, *COMBINING)
    )
    return ReferenceTable(title="Template directives", entries=entries)
