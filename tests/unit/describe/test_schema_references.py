# SPDX-License-Identifier: Apache-2.0
"""Tests for the schema references exposed by describe."""

from typing import TYPE_CHECKING, get_args

import pytest

from wio.describe.registry import describe_command
from wio.formats import schema
from wio.formats.rendering import KEYS
from wio.models.config import DEFAULT_HARNESSES, HierarchyMode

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
        "bundle.harnesses.<name>.size_threshold",
        "actions.<name>.after",
        "roots.<name>.paths",
        "stages.<name>.goal",
        "rule_presets.<name>.rules_include",
        "rulesets.<name>.alias",
        "harnesses.<name>.session",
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
        ("config", "stages", "[stages.<name>]"),
        ("config", "stage roots", schema.WORK_ROOT_TOKEN),
        ("templates", "template name", schema.TEMPLATE_FORBIDDEN_KEY),
        ("templates", "heading directives", "#" * schema.DIRECTIVE_HEADING_LEVEL),
        (
            "rules",
            "ruleset location",
            f"{schema.DEFAULT_RULES_DIR}/<ruleset>/{schema.RULESET_MANIFEST_FILENAME}",
        ),
        ("trailers", "--cite", "KEY=RESULT"),
    ],
)
def test_reference_value_matches_format(name: str, key: str, expected: str) -> None:
    """The reference pairs a field or option with its documented format."""
    # Given the command, row key, and required format
    # When rows in the command's reference tables are read
    tables = describe_command(name).references

    # Then a row shows the format alongside the matching key
    assert any(
        row.key == key and row.value == expected
        for table in tables
        for row in table.entries
    )


def test_contract_layout_modes_match_config() -> None:
    """The contracts reference lists every supported hierarchy mode."""
    # Given the modes the project config accepts
    modes = get_args(HierarchyMode.__value__)

    # When the alternatives in the layout row are read
    value = _reference_rows("contracts")["layout"].value

    # Then both sides describe the same modes
    assert {mode.strip() for mode in value.split("|")} == set(modes)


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
        ("config", "built-in harnesses", tuple(DEFAULT_HARNESSES)),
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
        ("config", "WIO_*", ("log.record_env_vars",)),
        (
            "contracts",
            "metadata keys",
            (repr(schema.RESERVED_WORK_ID), schema.DESCENDANTS_ROOT_TOKEN),
        ),
        ("contracts", "layout", (schema.DEFAULT_CONTRACT_FILENAME,)),
        ("contracts", "items and item ids", ("pattern",)),
        ("rules", "manifest keys", schema.RULESET_PRESET_KEYS),
        ("rules", "selection precedence", ("rules_always_exclude",)),
        ("trailers", "--cite", ("gates.results",)),
        (
            "describe",
            "harness threshold",
            ("note:", "stderr", "--inline", "bare or explicit --output omit"),
        ),
        (
            "describe",
            "--output [<path>]",
            ("omit the auto-spill stderr note",),
        ),
    ],
)
def test_reference_row_includes_schema_tokens(
    name: str, key: str, tokens: tuple[str, ...]
) -> None:
    """Authoring rows identify the schema tokens that belong to their topic."""
    # Given the command, row key, and tokens it describes
    # When the value and description for that row are read
    row = _reference_rows(name)[key]

    # Then the guidance for this topic uses the format owner's tokens
    assert all(token in row.value or token in row.description for token in tokens)


@pytest.mark.parametrize("name", ["contracts", "templates", "rules"])
def test_metadata_reference_matches_schema(name: str) -> None:
    """Metadata guidance gives the placement and markers for both block forms."""
    # Given the metadata block syntax accepted by the format reader
    tokens = (
        schema.METADATA_COMMENT_OPEN,
        schema.METADATA_COMMENT_CLOSE,
        schema.METADATA_FRONT_MATTER_DELIMITER,
        f"{schema.METADATA_MARKER_KEY} = {schema.METADATA_MARKER_VERSION}",
    )

    # When the metadata row is read
    row = _reference_rows(name)["metadata block"]

    # Then it locates both forms on the first line and includes the shared markers
    assert row.value.casefold() in {"line 1", "first line"}
    assert all(token in row.description for token in tokens)


@pytest.mark.parametrize(
    ("name", "topics"),
    [
        (
            "config",
            {
                "judge",
                "WIO_AUTO",
                "WIO_HOME",
                "WIO_LOG",
                "WIO_PREFER_HARNESS",
                "WIO_*",
            },
        ),
        (
            "rules",
            {
                "config.toml references",
                "ruleset.toml references",
            },
        ),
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


def test_pipeline_and_retired_dependency_guidance() -> None:
    """Trailers and contracts describe Wio-Pipeline and recorded verification."""
    # Given the trailers and contracts descriptors
    trailers = describe_command("trailers")
    contracts = describe_command("contracts")

    # When their invariants and reference rows are joined
    trailer_text = " ".join(
        (
            *trailers.invariants,
            *(
                row.description
                for table in trailers.references
                for row in table.entries
            ),
        )
    )
    contract_text = " ".join(contracts.invariants)

    # Then trailers covers emission, enforcement, and folding of Wio-Pipeline,
    # and contracts states recorded-pipeline retired verification
    assert "Wio-Pipeline" in trailer_text
    assert "immediately after `Wio-Action`" in trailer_text
    assert "missing or mismatched `Wio-Pipeline`" in trailer_text
    assert "Folding preserves `Wio-Pipeline`" in trailer_text
    assert "Wio-Pipeline" in contract_text
    assert "rather than current template candidates" in contract_text
    assert "under current pipelines" not in contract_text


def test_builtin_harnesses_reference_separates_parent_and_root() -> None:
    """Config reference derives distinct `parent` and `root` defaults from code."""
    # Given the config command's built-in harnesses reference row
    row = _reference_rows("config")["built-in harnesses"]

    # When its description is inspected
    description = row.description

    # Then it separates harnesses.<name>.parent and harnesses.<name>.root and
    # reflects the built-in mappings accurately
    assert "harnesses.<name>.parent" in description
    assert "harnesses.<name>.root" in description
    assert "antigravity maps ANTIGRAVITY_ROOT_CONVERSATION_ID to root" in description
    assert "codex maps CODEX_SESSION_ID to parent" in description
    assert "claude-code sets neither" in description
    assert "ANTIGRAVITY_ROOT_CONVERSATION_ID to parent" not in description
