# SPDX-License-Identifier: Apache-2.0
"""Code-derived authoring references for schema-bearing commands."""

from wio.describe.models import ReferenceEntry, ReferenceTable
from wio.formats import schema as s
from wio.formats.rendering import KEYS
from wio.models.config import Log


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
            "Use in stages.<name>.roots for the Work's roots.",
        ),
        _entry(
            "action references",
            f"{s.DEPENDENCIES_ACTION_PREFIX}<action>, "
            f"{s.DESCENDANTS_ACTION_PREFIX}<action>",
            "Use in actions.<name>.after and invalidated_by.",
        ),
        _entry(
            "skill lookup",
            ", ".join(s.SKILL_DIRECTORIES),
            f"Searched after skills.paths for <skill>/{s.SKILL_FILE}.",
        ),
        _entry(
            "built-in log harnesses",
            ", ".join(Log().harnesses),
            "Built-in harness definitions; config can override them.",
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
            "layout",
            "flat | nesting",
            f"In nesting a marked file cannot sit directly in works.dir, and "
            f"each directory holds at most one Work. contracts new defaults to "
            f"<works.dir>/<slug>/{s.DEFAULT_CONTRACT_FILENAME}.",
        ),
        _entry(
            "items and item ids",
            "heading | list item",
            "Items are headings one level below a section, or top-level list "
            "items when there are no such headings; item ids match the "
            "section's pattern.",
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
            f"{', '.join(s.RULESET_PRESET_KEYS)}.",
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
            "Each layer applies after the previous layer.",
        ),
    )


def _trailers() -> tuple[ReferenceEntry, ...]:
    """Describe record keys in renderer order, citations, and exemptions."""
    values = (
        "Work id(s) or none",
        "action",
        "stage",
        "item ids",
        "gate result",
        "agent or human",
    )
    descriptions = (
        "none allows no other key.",
        "Action name.",
        "Stage name.",
        "Item ids separated by comma and space.",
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
            "KEY is an item id or <ruleset>.<CODE>; RESULT is in gates.results. "
            "Citations require --result and are recorded in the review event.",
        ),
        _entry(
            "exempt commit subjects",
            ", ".join(repr(prefix) for prefix in s.EXEMPT_COMMIT_SUBJECT_PREFIXES),
            "These subject prefixes are exempt from trailers.",
        ),
    )


def schema_references(name: str) -> tuple[ReferenceTable, ...]:
    """Return the file-format reference tables associated with a command."""
    tables = {
        "config": ("Config authoring", _config),
        "contracts": ("Contract file format", _contracts),
        "templates": ("Template file format", _templates),
        "rules": ("Rules file format", _rules),
        "trailers": ("Trailer format", _trailers),
    }
    table = tables.get(name)
    return (ReferenceTable(title=table[0], entries=table[1]()),) if table else ()
