# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for code-derived schema and file-format reference tables."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_config_exposes_concrete_open_tables_and_env_vars(
    wio: Wio,
) -> None:
    """AC-1: `wio describe config` emits concrete open tables and env controls."""
    # Given no repository or config
    del wio
    # When `wio describe config` and `wio describe config --json` run
    # Then open tables, binding rules, tokens, skills, harnesses, and env appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_contracts_exposes_authoring_reference_tables(wio: Wio) -> None:
    """AC-2: `wio describe contracts` emits metadata, layout, and item tables."""
    # Given no repository or config
    del wio
    # When `wio describe contracts` and `wio describe contracts --json` run
    # Then metadata forms, keys, reserved id, flat/nesting rules, and item ids appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_templates_exposes_directives_and_file_schema_tables(
    wio: Wio,
) -> None:
    """AC-3: `wio describe templates` emits directives and template schema tables."""
    # Given no repository or config
    del wio
    # When `wio describe templates` and `wio describe templates --json` run
    # Then Template directives, metadata, keys, `name`, and `##` headings appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_rules_exposes_layout_schema_and_precedence_tables(
    wio: Wio,
) -> None:
    """AC-4: `wio describe rules` emits layout, schemas, references, and layers."""
    # Given no repository or config
    del wio
    # When `wio describe rules` and `wio describe rules --json` run
    # Then ruleset layout, manifest schema, rule schema, references, and layers appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_trailers_exposes_keys_citations_and_exemptions_tables(
    wio: Wio,
) -> None:
    """AC-5: `wio describe trailers` emits keys, `--cite`, and exempt prefixes."""
    # Given no repository or config
    del wio
    # When `wio describe trailers` and `wio describe trailers --json` run
    # Then all six Wio-* keys, Wio-Work: none, `--cite`, and exempt prefixes appear


@pytest.mark.skip(reason="pending wiring and implementation of 16qthq")
@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_schema_commands_remain_offline_and_deterministic(
    wio: Wio,
) -> None:
    """Constraints: schema-bearing `wio describe` stays offline and deterministic."""
    # Given no repository or config
    del wio
    # When each schema-bearing command runs twice as text and JSON
    # Then outputs are deterministic, single-line JSON, and end with one newline
