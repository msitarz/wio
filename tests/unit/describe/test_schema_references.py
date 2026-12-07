# SPDX-License-Identifier: Apache-2.0
"""Unit tests for code-derived schema and file-format reference tables."""

import pytest


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_config_open_tables_display_concrete_value_types() -> None:
    """AC-1: non-dataclass open tables emit concrete `table[str, ...]` types."""
    # Given the config command descriptor
    # When describe_command('config') is called
    # Then non-dataclass open tables show concrete types and dataclass ones stay flat


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_config_references_document_rules_and_env_vars() -> None:
    """AC-1: config references document binding, gates, tokens, skills, and env."""
    # Given the config command descriptor
    # When its reference tables are inspected
    # Then binding rules, gate rules, tokens, skills, harnesses, and env vars appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_contracts_references_document_metadata_layout_and_item_ids() -> None:
    """AC-2: contracts references document metadata, layout, and item ids."""
    # Given the contracts command descriptor
    # When its reference tables are inspected
    # Then metadata forms, keys, reserved id, layout rules, and item extraction appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_templates_references_preserve_directives_and_document_schema() -> None:
    """AC-3: templates references preserve directives and add metadata/heading docs."""
    # Given the templates command descriptor
    # When its reference tables are inspected
    # Then Template directives stay intact and metadata, `name`, and `##` appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_rules_references_document_layout_schemas_and_precedence() -> None:
    """AC-4: rules references document layout, schemas, references, and layers."""
    # Given the rules command descriptor
    # When its reference tables are inspected
    # Then ruleset layout, manifest/rule keys, references, and four layers appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_trailers_references_derive_from_keys_and_document_exemptions() -> None:
    """AC-5: trailers references preserve KEYS order and document `--cite`."""
    # Given the trailers command descriptor and wio.formats.rendering.KEYS
    # When its reference tables are inspected
    # Then all six keys appear in order with `Wio-Work: none`, `--cite`, and prefixes


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
def test_reference_tables_derive_from_shared_schema_constants() -> None:
    """AC-6: reference tables stay synchronized with wio.formats and wio.models."""
    # Given shared schema constants in wio.formats and wio.models
    # When describe_command builds reference tables for the five commands
    # Then reference entries match the shared constants without duplication


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("config", "Config authoring"),
        ("contracts", "Contract file format"),
        ("templates", "Template file format"),
        ("rules", "Rules file format"),
        ("trailers", "Trailer format"),
    ],
)
def test_schema_reference_wiring(name: str, title: str) -> None:
    """Each schema-bearing command exposes its file-format table boundary."""
    from wio.describe.registry import describe_command

    # Given a schema-bearing command
    # When its description is built
    description = describe_command(name)

    # Then its file-format reference table is attached
    assert title in {table.title for table in description.references}
