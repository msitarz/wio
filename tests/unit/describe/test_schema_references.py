# SPDX-License-Identifier: Apache-2.0
"""Tests for the schema references exposed by describe."""

from typing import TYPE_CHECKING

import pytest

from wio.describe.registry import describe_command
from wio.formats import schema
from wio.formats.rendering import KEYS
from wio.models.config import Log

if TYPE_CHECKING:
    from wio.describe.models import ReferenceEntry


def _reference_rows(name: str) -> dict[str, ReferenceEntry]:
    """Index a command's reference entries by key across all tables."""
    return {
        entry.key: entry
        for table in describe_command(name).references
        for entry in table.entries
    }


def test_config_open_table_types() -> None:
    """Concrete open-table types coexist with flattened dataclass members."""
    # Given the nested fields the config schema must still describe
    nested_fields = {
        "actions.<name>.after",
        "roots.<name>.paths",
        "stages.<name>.goal",
        "rule_presets.<name>.rules_include",
        "rulesets.<name>.alias",
        "log.harnesses.<name>.session",
    }

    # When the config schema entries are indexed
    entries = _reference_rows("config")

    # Then concrete types and nested fields are present
    assert entries["works.defaults.actions"].value == "table[str, str | list[str]]"
    assert entries["templates.kinds"].value == "table[str, str]"
    assert entries["stage_presets"].value == "table[str, list[str]]"
    assert nested_fields <= entries.keys()


@pytest.mark.parametrize(
    ("name", "key", "expected"),
    [
        ("config", "stage roots", schema.WORK_ROOT_TOKEN),
        ("templates", "template name", schema.TEMPLATE_FORBIDDEN_KEY),
        ("templates", "heading directives", "#" * schema.DIRECTIVE_HEADING_LEVEL),
        (
            "rules",
            "ruleset location",
            f"{schema.DEFAULT_RULES_DIR}/<ruleset>/{schema.RULESET_MANIFEST_FILENAME}",
        ),
    ],
)
def test_reference_value_matches_schema(name: str, key: str, expected: str) -> None:
    """A reference row reports the value used by its format owner."""
    # Given the command, row key, and schema value
    # When the row is read from the reference tables
    row = _reference_rows(name)[key]

    # Then its value agrees with the schema
    assert row.value == expected


@pytest.mark.parametrize(
    ("name", "key", "expected"),
    [
        (
            "config",
            "action references",
            (
                f"{schema.DEPENDENCIES_ACTION_PREFIX}<action>",
                f"{schema.DESCENDANTS_ACTION_PREFIX}<action>",
            ),
        ),
        ("config", "skill lookup", schema.SKILL_DIRECTORIES),
        ("config", "built-in log harnesses", tuple(Log().harnesses)),
        (
            "contracts",
            "metadata keys",
            (*schema.CONTRACT_METADATA_KEYS, *schema.CONTRACT_OPTIONAL_KEYS),
        ),
        ("templates", "metadata keys", schema.TEMPLATE_METADATA_KEYS),
        ("rules", "manifest keys", schema.RULESET_MANIFEST_KEYS),
        ("rules", "rule metadata keys", schema.RULE_METADATA_KEYS),
        (
            "trailers",
            "exempt commit subjects",
            tuple(repr(prefix) for prefix in schema.EXEMPT_COMMIT_SUBJECT_PREFIXES),
        ),
    ],
)
def test_reference_list_matches_schema(
    name: str, key: str, expected: tuple[str, ...]
) -> None:
    """A list in a reference row matches the values its format owner exposes."""
    # Given the command, row key, and values supplied by the format owner
    # When the advertised list is read from that row
    values = {value.strip() for value in _reference_rows(name)[key].value.split(",")}

    # Then the row contains exactly the schema values
    assert values == set(expected)


@pytest.mark.parametrize(
    ("name", "key", "tokens"),
    [
        ("config", "skill lookup", (schema.SKILL_FILE,)),
        (
            "contracts",
            "metadata keys",
            (repr(schema.RESERVED_WORK_ID), schema.DESCENDANTS_ROOT_TOKEN),
        ),
        ("contracts", "layout", (schema.DEFAULT_CONTRACT_FILENAME,)),
        ("rules", "manifest keys", schema.RULESET_PRESET_KEYS),
    ],
)
def test_reference_description_includes_schema_tokens(
    name: str, key: str, tokens: tuple[str, ...]
) -> None:
    """Authoring prose identifies the schema tokens that belong to its row."""
    # Given the command, row key, and tokens it describes
    # When the description for that row is read
    description = _reference_rows(name)[key].description

    # Then the description uses the format owner's tokens
    assert all(token in description for token in tokens)


@pytest.mark.parametrize("name", ["contracts", "templates", "rules"])
def test_metadata_reference_matches_schema(name: str) -> None:
    """Metadata guidance presents both block forms and their current marker."""
    # Given the metadata block syntax accepted by the format reader
    tokens = (
        schema.METADATA_COMMENT_OPEN,
        schema.METADATA_COMMENT_CLOSE,
        schema.METADATA_FRONT_MATTER_DELIMITER,
        f"{schema.METADATA_MARKER_KEY} = {schema.METADATA_MARKER_VERSION}",
    )

    # When the metadata row is read
    description = _reference_rows(name)["metadata block"].description

    # Then it includes both forms and the shared marker
    assert all(token in description for token in tokens)


@pytest.mark.parametrize(
    ("name", "topics"),
    [
        (
            "config",
            {
                "stages",
                "judge",
                "WIO_AUTO",
                "WIO_HOME",
                "WIO_LOG",
                "WIO_PREFER_HARNESS",
                "WIO_*",
            },
        ),
        ("contracts", {"items and item ids"}),
        (
            "rules",
            {
                "config.toml references",
                "ruleset.toml references",
                "selection precedence",
            },
        ),
        ("trailers", {"--cite"}),
    ],
)
def test_reference_covers_authoring_topics(name: str, topics: set[str]) -> None:
    """Authoring guidance includes the required topics in each command's reference."""
    # Given the authoring topics required by the contract
    # When the command's reference rows are indexed
    entries = _reference_rows(name)

    # Then each topic has its own entry
    assert topics <= entries.keys()


def test_trailer_keys_match_renderer_order() -> None:
    """The key rows follow the renderer's exact order."""
    # Given the shared record keys
    # When the trailer reference rows are inspected
    tables = describe_command("trailers").references
    # Then the key rows match the renderer
    assert (
        tuple(row.key for table in tables for row in table.entries if row.key in KEYS)
        == KEYS
    )
