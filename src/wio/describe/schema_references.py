# SPDX-License-Identifier: Apache-2.0
"""Code-derived authoring references for schema-bearing commands."""

from wio.describe.models import ReferenceEntry, ReferenceTable
from wio.formats import schema as s
from wio.formats.rendering import KEYS
from wio.models.config import DEFAULT_HARNESSES


def _entry(key: str, value: str, description: str) -> ReferenceEntry:
    """Build a reference row."""
    return ReferenceEntry(key, value, description)


def _metadata() -> ReferenceEntry:
    """Describe the shared first-line metadata block forms."""
    return _entry(
        "metadata block",
        "line 1",
        f"Start with {s.METADATA_COMMENT_OPEN} and close with "
        f"{s.METADATA_COMMENT_CLOSE}; or use "
        f"{s.METADATA_FRONT_MATTER_DELIMITER}, then {s.METADATA_MARKER_KEY} "
        f"= {s.METADATA_MARKER_VERSION}, and close with "
        f"{s.METADATA_FRONT_MATTER_DELIMITER}. The block contains TOML.",
    )


def _harness_lineage_summary() -> str:
    """Describe built-in harness `parent` and `root` variable mappings."""
    parts: list[str] = []
    for name, harness in DEFAULT_HARNESSES.items():
        clauses = [
            f"{', '.join(values)} to {label}"
            for label, values in (("parent", harness.parent), ("root", harness.root))
            if values
        ]
        summary = f"maps {' and '.join(clauses)}" if clauses else "sets neither"
        parts.append(f"{name} {summary}")
    return "; ".join(parts)


def _config() -> tuple[ReferenceEntry, ...]:
    """Describe config authoring constraints and environment controls."""
    return (
        _entry(
            "stages",
            "[stages.<name>]",
            "Stages are top-level, not nested in actions. Bind them through "
            "works.defaults.actions, template [actions], or contract "
            "[actions].",
        ),
        _entry(
            "judge",
            "human | omitted",
            "Use gate = true with an omitted judge for an agent gate. "
            'Use gate = true with judge = "human" for a human gate, which '
            'forbids goal, skill, and session = "fresh". A non-gate has no '
            "effective judge. Non-human stages require exactly one of goal or skill.",
        ),
        _entry(
            "stage roots",
            s.WORK_ROOT_TOKEN,
            "Use @work for the Work's roots; omit roots to inherit them, or "
            "set roots = [] to select no roots.",
        ),
        _entry(
            "action references",
            f"{s.DEPENDENCIES_ACTION_PREFIX}<action>, "
            f"{s.DESCENDANTS_ACTION_PREFIX}<action>",
            "Use in actions.<name>.after and invalidated_by; both accept "
            "plain action names, @dependencies:<action>, and "
            "@descendants:<action>.",
        ),
        _entry(
            "stage overrides",
            "stages.<name>.next_metadata | stages.<name>.harnesses.<name>",
            "stages.<name>.session (any | fresh) and optional "
            "stages.<name>.next_metadata (orchestrator hint for wio next, "
            "never emitted in wio context) may be overridden per harness under "
            "[stages.<name>.harnesses.<name>] for harnesses in top-level "
            "harnesses "
            '(unknown names and human-gate session = "fresh" overrides fail '
            "wio config check). Unset override fields inherit stage defaults; "
            'next_metadata = "" clears a stage default to unset. Resolution '
            "matches top-level harnesses session variables via "
            "WIO_PREFER_HARNESS / prefer_harness and falls back to stage "
            "defaults when unmatched or ambiguous.",
        ),
        _entry(
            "action ordering",
            "after | invalidated_by",
            "after orders proposals: it refuses unknown @ scopes and a "
            "same-Work on_demand action whose completion_ref is unset, but "
            "allows a same-Work on_demand action with completion_ref set and "
            "scoped @dependencies:/@descendants: targets. invalidated_by implies "
            "no order and emits a non-blocking note for other @ entries.",
        ),
        _entry(
            "scheduling and staleness",
            f"after | invalidated_by | {s.DEPENDENCIES_ACTION_PREFIX}<action>",
            "after orders non-on_demand actions (ties alphabetically) and blocks "
            "until listed targets complete, including @dependencies:<action> "
            "across depends_on Works. invalidated_by discards records up to the "
            "latest matching direct, @dependencies:<action>, or "
            "@descendants:<action> record so older runs become stale.",
        ),
        _entry(
            "stage_presets vs works.defaults.actions",
            "[stage_presets.<name>] | [works.defaults.actions]",
            "stage_presets defines named stage lists; works.defaults.actions "
            "maps actions to a stage preset name or inline stage list for "
            "Works without a template, overridden by template or contract "
            "[actions] ([] removes an action).",
        ),
        _entry(
            "hierarchy modes",
            "flat | nesting",
            "works.hierarchy: nesting derives parent-child relationships from "
            "subdirectories and enables section inheritance and @descendants; "
            "flat treats every Work as a leaf.",
        ),
        _entry(
            "root-to-ruleset reachability",
            "rule_presets | root_independent",
            "A selected rule applies only when reached by a selected root's "
            "rule_presets or when its ruleset sets root_independent = true. A "
            "root's rule_presets must not reach a root_independent = true "
            "ruleset: wio rules check errors.",
        ),
        _entry(
            "rules directory",
            f"{s.DEFAULT_RULES_DIR}/<ruleset>/{s.RULESET_MANIFEST_FILENAME}",
            "Fixed location for rulesets and rule files; there is no "
            "rules.dir config key.",
        ),
        _entry(
            "skill lookup",
            ", ".join(s.SKILL_DIRECTORIES),
            f"Searched after skills.paths for <skill>/{s.SKILL_FILE}.",
        ),
        _entry(
            "size threshold",
            "bundle.size_threshold | bundle.harnesses.<name>.size_threshold",
            "Optional integer UTF-8 byte limit (overridable under "
            "[bundle.harnesses.<name>] for harnesses in top-level harnesses; "
            "unknown names fail wio config check): emits inline-only wio "
            "context body-size warnings when configured (suppressed on file "
            "delivery), and sets the automatic temp-file delivery threshold "
            "for harness wio context and wio describe calls (4096 bytes when "
            "unset; resolved via WIO_PREFER_HARNESS / prefer_harness or the "
            "minimum across ambiguous matches).",
        ),
        _entry(
            "built-in harnesses",
            ", ".join(DEFAULT_HARNESSES),
            "Built-in harness definitions; config can override them "
            "(harnesses.<name>.parent and harnesses.<name>.root are distinct: "
            f"{_harness_lineage_summary()}).",
        ),
        _entry(
            "WIO_AUTO",
            "1/true/yes/on | unset/empty/0/false/no/off",
            "Enables or disables automatic human gates; invalid values exit 2.",
        ),
        _entry("WIO_HOME", "absolute path", "Defaults to ~/.agents/wio."),
        _entry("WIO_LOG", "off", "Setting off disables event logging."),
        _entry(
            "WIO_PREFER_HARNESS",
            "comma-separated harness names | none",
            "Overrides the preference; none clears it when resolving multiple matches.",
        ),
        _entry(
            "WIO_*",
            "environment",
            "Set WIO_* variables are always recorded in event envelopes "
            "regardless of log.record_env_vars.",
        ),
    )


def _contracts() -> tuple[ReferenceEntry, ...]:
    """Describe Work contract metadata and organization."""
    return (
        _metadata(),
        _entry(
            "metadata keys",
            ", ".join((*s.CONTRACT_METADATA_KEYS, *s.CONTRACT_OPTIONAL_KEYS)),
            f"id = {s.RESERVED_WORK_ID!r} is reserved; roots may contain "
            f"{s.DESCENDANTS_ROOT_TOKEN}. actions and x are tables.",
        ),
        _entry(
            "ignored and table keys",
            "tracks | [x] | [actions]",
            "tracks accepts any value and is ignored by wio contracts check. "
            "[x] is an exempt non-wio TOML table. [actions] maps action names "
            "to a stage preset name or a list of stage names.",
        ),
        _entry(
            "roots and sections",
            f'roots = ["{s.DESCENDANTS_ROOT_TOKEN}"]',
            f'roots = ["{s.DESCENDANTS_ROOT_TOKEN}"] unions the descendants\' '
            "roots. Under works.hierarchy = nesting, inherit sections resolve "
            "against ancestor contracts.",
        ),
        _entry(
            "skeleton --keep",
            "--keep <key>",
            "--keep <key> carries the key from the existing Work's metadata "
            "block. --keep refuses id, template, depends_on, and wio (exit 2) "
            "because the skeleton manages them.",
        ),
        _entry(
            "layout",
            "flat | nesting",
            f"In nesting a marked file cannot sit directly in works.dir, and "
            f"each directory holds at most one Work. contracts new defaults to "
            f"<works.dir>/<slug>/{s.DEFAULT_CONTRACT_FILENAME}.",
        ),
        _entry(
            "work id",
            "6 chars from 0123456789abcdefghjkmnpqrstvwxyz",
            "6 characters from the 32-character alphabet (excluding i, l, "
            "o, u); wio contracts new draws candidates and collision-checks "
            f"against all existing Work ids in the tree; id = "
            f"{s.RESERVED_WORK_ID!r} is reserved.",
        ),
        _entry(
            "items and item ids",
            "heading | list item",
            "Items are headings one level below a section, or top-level list "
            "items when there are no such headings; item ids match the "
            "section's pattern=<regex> directive and back Wio-Items "
            "(wio trailers --items) and --cite <KEY=RESULT>.",
        ),
    )


def _templates() -> tuple[ReferenceEntry, ...]:
    """Describe template metadata and headings."""
    return (
        _metadata(),
        _entry(
            "metadata keys",
            ", ".join(s.TEMPLATE_METADATA_KEYS),
            "kind is required; shape is a free string such as leaf or parent; "
            "actions and contract are tables.",
        ),
        _entry(
            "metadata tables",
            "[contract] | [actions]",
            "[contract] holds default contract metadata keys copied into "
            "generated skeletons; the skeleton ignores id and template. "
            "[actions] maps action names to a stage preset name or a list of "
            "stage names.",
        ),
        _entry(
            "entry template resolution",
            "[templates.kinds.<kind>]",
            "wio contracts new [<kind>] resolves the entry template from "
            "[templates.kinds.<kind>] when --template is omitted.",
        ),
        _entry(
            "template name",
            s.TEMPLATE_FORBIDDEN_KEY,
            "The name key is forbidden: the filename without .md is the template name.",
        ),
        _entry(
            "heading directives",
            "#" * s.DIRECTIVE_HEADING_LEVEL,
            "Directives are read on level-2 headings only.",
        ),
    )


def _rules() -> tuple[ReferenceEntry, ...]:
    """Describe ruleset files, references, and selection precedence."""
    return (
        _entry(
            "ruleset location",
            f"{s.DEFAULT_RULES_DIR}/<ruleset>/{s.RULESET_MANIFEST_FILENAME}",
            "Each ruleset requires the manifest; an empty manifest is valid "
            "when no rule files exist.",
        ),
        _entry(
            "manifest keys",
            ", ".join(s.RULESET_MANIFEST_KEYS),
            f"description is optional. [families] maps uppercase prefixes to "
            f"topics and is required for every family used by rule files. "
            "[rule_presets.<name>] is optional and accepts "
            f"{', '.join(s.RULESET_PRESET_KEYS)}. Set alias and "
            "root_independent in config.toml under [rulesets.<name>], not "
            "ruleset.toml.",
        ),
        _entry(
            "rule files",
            f"{s.DEFAULT_RULES_DIR}/<ruleset>/",
            f"rule files may sit anywhere inside {s.DEFAULT_RULES_DIR}/<ruleset>/; "
            f"{s.RULESET_MANIFEST_FILENAME} sits at the ruleset root. wio rules "
            "new creates <CODE>-<name>.md.",
        ),
        _metadata(),
        _entry(
            "rule metadata keys",
            ", ".join(s.RULE_METADATA_KEYS),
            "code is uppercase letters and digits; name is lowercase "
            "hyphenated; description is an optional single line.",
        ),
        _entry(
            "config.toml references",
            "<ruleset>.<CODE> | <ruleset>.<FAMILY> | <ruleset>.all | "
            "<ruleset>.<preset> | <config_preset>",
            "Ruleset aliases may replace ruleset names.",
        ),
        _entry(
            "ruleset.toml references",
            "unqualified own items",
            "Only items in the same ruleset may be referenced, without a "
            "ruleset qualifier.",
        ),
        _entry(
            "selection precedence",
            "roots presets → stage includes/excludes → rules_always_include → "
            "rules_always_exclude",
            "Each layer applies after the previous layer: rules_always_include "
            "then rules_always_exclude run last.",
        ),
        _entry(
            "root binding",
            "rule_presets | root_independent",
            "A rule applies only when reached by a selected root's rule_presets "
            "or when its ruleset sets root_independent = true. A root's "
            "rule_presets must not reach a root_independent = true ruleset: "
            "wio rules check errors.",
        ),
    )


def _trailers() -> tuple[ReferenceEntry, ...]:
    """Describe record keys in renderer order, citations, and exemptions."""
    values = (
        "Work id(s) or none",
        "action",
        "stage names",
        "stage",
        "item ids",
        "gate result",
        "agent or human",
    )
    descriptions = (
        "none allows no other key.",
        "Action name.",
        (
            "Auto-emitted stage pipeline (comma and space); required by "
            "check --require, preserved by fold, optional on plain check."
        ),
        "Stage name.",
        "Item ids separated by comma and space, matching section pattern= ids.",
        "A result from gates.results.",
        "The gate's judge.",
    )
    return (
        *tuple(
            _entry(key, value, description)
            for key, value, description in zip(KEYS, values, descriptions, strict=True)
        ),
        _entry(
            "--cite",
            "KEY=RESULT",
            "Item id or <ruleset>.<CODE>; RESULT in gates.results; logged only.",
        ),
        _entry(
            "exempt commit subjects",
            ", ".join(repr(prefix) for prefix in s.EXEMPT_COMMIT_SUBJECT_PREFIXES),
            "Exempt from check --require.",
        ),
    )


def _next() -> tuple[ReferenceEntry, ...]:
    """Describe action scheduling, staleness, and `wio next` output shapes."""
    return (
        _entry(
            "scheduling and staleness",
            f"after | invalidated_by | {s.DEPENDENCIES_ACTION_PREFIX}<action>",
            "after orders non-on_demand actions (ties alphabetically) and blocks "
            "on incomplete targets (including @dependencies:<action>). "
            "invalidated_by discards records up to the latest matching record.",
        ),
        _entry(
            "pipeline resolution",
            "stage_presets | works.defaults.actions",
            "Checks contract [actions], template [actions], then "
            "works.defaults.actions; expands stage_presets.",
        ),
        _entry(
            "stage resolution",
            "stages.<name>.harnesses.<name> | WIO_PREFER_HARNESS | prefer_harness",
            "Resolves session and next_metadata for the active harness "
            "(disambiguated by WIO_PREFER_HARNESS, then prefer_harness). "
            'Unset fields inherit defaults; next_metadata = "" omits it; '
            "unmatched or ambiguous falls back to defaults.",
        ),
        _entry(
            "text fields",
            "stage | reason | command | follow-up | status | blocked by",
            "Empty: 'No Works are ready.'. Ready: 'stage: <action> / <stage>' "
            "(optional flags, e.g. '[gate, session: fresh, judge: human]'; "
            "'agent' omitted), 'reason:', optional 'prolog:'/'next metadata:', "
            "'command:', 'follow-up:'. Blocked: 'status: blocked', optional "
            "'blocked by:', 'reason:', optional 'awaiting ref:'. Done: "
            "'status: done', 'reason:'. Optional 'epilog (<action>, ...):'.",
        ),
        _entry(
            "--json NextStep keys",
            "work_id, title, status, action, stage, gate, session, judge, "
            "reason, blocked_by, command, follow_up",
            "Single-line JSON array ([] when empty) or one object for <work>; "
            "optional prolog, epilogs, completion_blockers, next_metadata.",
        ),
    )


def _describe() -> tuple[ReferenceEntry, ...]:
    """Describe `wio describe` delivery thresholds and override flags."""
    return (
        _entry(
            "--example",
            "File: <path> | examples",
            "Appends deterministic usage examples as File: <path> fenced blocks "
            "in text and under 'examples' in --json (omitted without --example).",
        ),
        _entry(
            "harness threshold",
            "4096 UTF-8 bytes | bundle.size_threshold | "
            "bundle.harnesses.<name>.size_threshold",
            "Reads bundle.size_threshold, bundle.harnesses.<name>.size_threshold, "
            "top-level harnesses, and prefer_harness best-effort without "
            "requiring git or valid config (default 4096 bytes and built-in "
            "harnesses; resolving multiple matches via WIO_PREFER_HARNESS / "
            "prefer_harness or the minimum threshold). Harness outputs > "
            "threshold write .txt "
            "or .json under $TMPDIR/wio/describe/, print only the path on "
            "stdout, and emit a one-line note: on stderr reporting the byte "
            "count, path, and --inline (bare or explicit --output omit the "
            "note).",
        ),
        _entry(
            "--output [<path>]",
            "mutually exclusive with --inline",
            "Bare --output writes under $TMPDIR/wio/describe/ and prints its "
            "path; --output <path> writes to <path> and prints <path>; both "
            'omit the auto-spill stderr note. --output "" or combining '
            "--output and --inline exits 2.",
        ),
        _entry(
            "--inline",
            "stdout override",
            "Forces inline stdout output even in a harness above threshold; "
            "never writes clone log events.",
        ),
    )


def schema_references(name: str) -> tuple[ReferenceTable, ...]:
    """Return the file-format reference tables associated with a command."""
    tables = {
        "config": ("Config authoring", _config),
        "contracts": ("Contract file format", _contracts),
        "describe": ("Describe delivery and flags", _describe),
        "next": ("Next scheduling and output shapes", _next),
        "templates": ("Template file format", _templates),
        "rules": ("Rules file format", _rules),
        "trailers": ("Trailer format", _trailers),
    }
    table = tables.get(name)
    return (ReferenceTable(title=table[0], entries=table[1]()),) if table else ()
