# SPDX-License-Identifier: Apache-2.0
"""Tests for the schema references exposed by describe."""

import pytest

from wio.describe.registry import describe_command
from wio.formats import schema
from wio.formats.rendering import KEYS
from wio.models.config import Log


def _reference_text(name: str) -> str:
    """Collect the visible contents of a command's reference tables."""
    return " ".join(
        f"{entry.key} {entry.value} {entry.description}"
        for table in describe_command(name).references
        for entry in table.entries
    )


def test_config_open_table_types() -> None:
    """Concrete open-table types coexist with flattened dataclass members."""
    # Given the config descriptor
    # When the config schema entries are indexed
    entries = {e.key: e.value for e in describe_command("config").references[0].entries}
    # Then concrete types and dataclass fields are present
    assert entries["works.defaults.actions"] == "table[str, str | list[str]]"
    assert entries["templates.kinds"] == "table[str, str]"
    assert entries["stage_presets"] == "table[str, list[str]]"
    for key in (
        "actions.<name>.after",
        "roots.<name>.paths",
        "stages.<name>.goal",
        "rule_presets.<name>.rules_include",
        "rulesets.<name>.alias",
        "log.harnesses.<name>.session",
    ):
        assert key in entries


@pytest.mark.parametrize(
    ("name", "parts"),
    [
        (
            "config",
            (
                "[stages.<name>]",
                "works.defaults.actions",
                "judge",
                "session",
                "WIO_AUTO",
                "WIO_HOME",
                "WIO_LOG",
                "WIO_PREFER_HARNESS",
                "log.record_env_vars",
            ),
        ),
        (
            "contracts",
            ("line 1", "flat", "nesting", "pattern", "top-level list", "reserved"),
        ),
        (
            "templates",
            ("line 1", "kind is required", "free string", "filename", "level-2"),
        ),
        (
            "rules",
            (
                "line 1",
                "uppercase",
                "empty manifest",
                "unqualified",
                "roots presets",
                "rules_always_exclude",
            ),
        ),
        ("trailers", ("KEY=RESULT", "gates.results", "allows no other key")),
    ],
)
def test_authoring_references_cover_contract(name: str, parts: tuple[str, ...]) -> None:
    """Each schema-bearing command exposes its essential authoring rules."""
    # Given a schema-bearing command
    # When its references are collected
    text = _reference_text(name)
    # Then all specified authoring details are present
    for part in parts:
        assert part in text


def test_references_follow_shared_constants() -> None:
    """Reference tables stay synchronized with shared schema vocabulary."""
    # Given constants used by the format owners
    shared = {
        "config": (
            *schema.SKILL_DIRECTORIES,
            schema.SKILL_FILE,
            schema.WORK_ROOT_TOKEN,
            schema.DEPENDENCIES_ACTION_PREFIX,
            schema.DESCENDANTS_ACTION_PREFIX,
            *Log().harnesses,
        ),
        "contracts": (
            *schema.CONTRACT_METADATA_KEYS,
            *schema.CONTRACT_OPTIONAL_KEYS,
            schema.RESERVED_WORK_ID,
            schema.DESCENDANTS_ROOT_TOKEN,
            schema.DEFAULT_CONTRACT_FILENAME,
        ),
        "templates": (*schema.TEMPLATE_METADATA_KEYS, schema.TEMPLATE_FORBIDDEN_KEY),
        "rules": (
            schema.DEFAULT_RULES_DIR,
            schema.RULESET_MANIFEST_FILENAME,
            *schema.RULESET_MANIFEST_KEYS,
            *schema.RULESET_PRESET_KEYS,
            *schema.RULE_METADATA_KEYS,
        ),
        "trailers": schema.EXEMPT_COMMIT_SUBJECT_PREFIXES,
    }
    # When the command references are rendered as text
    texts = {name: _reference_text(name) for name in shared}
    # Then every shared value appears in the corresponding command
    for name, values in shared.items():
        assert all(value in texts[name] for value in values)
    for name in ("contracts", "templates", "rules"):
        assert all(
            value in texts[name]
            for value in (
                schema.METADATA_COMMENT_OPEN,
                schema.METADATA_COMMENT_CLOSE,
                schema.METADATA_FRONT_MATTER_DELIMITER,
            )
        )


def test_trailer_keys_match_renderer_order() -> None:
    """The key rows follow the renderer's exact order."""
    # Given the shared record keys
    # When the trailer reference rows are inspected
    entries = describe_command("trailers").references[0].entries
    # Then the key rows match the renderer
    assert tuple(entry.key for entry in entries[: len(KEYS)]) == KEYS


def test_template_directives_are_preserved() -> None:
    """Adding template format references leaves the directives table intact."""
    # Given the templates descriptor
    # When its reference titles are inspected
    titles = [table.title for table in describe_command("templates").references]
    # Then both directives and file-format references are present
    assert titles == ["Template directives", "Template file format"]
