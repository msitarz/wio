# SPDX-License-Identifier: Apache-2.0
"""Stubs for the `wio describe` authoring and reference gaps (Work ft53c8).

Each test states one acceptance criterion of the contract against the
registry's text; the implementation stage enables them.
"""

import json
from dataclasses import asdict

import pytest

from wio.describe import describe_command, describe_engine

STUB = pytest.mark.skip(reason="stub: enabled by the ft53c8 implementation stage")


def _command_text(name: str) -> str:
    """Join a command's invariants and reference rows into one searchable text."""
    command = describe_command(name)
    rows = (
        f"{entry.key} {entry.value} {entry.description}"
        for table in command.references
        for entry in table.entries
    )
    return " ".join((*command.invariants, *rows))


@STUB
def test_overview_points_to_command_describe_and_env_controls() -> None:
    """AC-1: the overview names `wio describe <command> [--json]` and `WIO_*`."""
    # Given the engine overview and its JSON form
    engine = describe_engine()

    # When the workflow text is read in both forms
    text = " ".join(step.summary for step in engine.workflow)
    as_json = json.dumps(asdict(engine))

    # Then both direct readers to per-command forms and the environment controls
    for rendered in (text, as_json):
        assert "wio describe <command> [--json]" in rendered
        assert "wio describe config" in rendered
        assert "WIO_HOME" in rendered
        assert "WIO_AUTO" in rendered


@STUB
@pytest.mark.parametrize(
    "term",
    [
        "continuable = false",
        "do not continue it",
        "invalidated_by",
        "implies no order",
        "completion_ref",
        "nesting",
        "flat",
        "root_independent",
    ],
)
def test_config_authoring_explains_stage_action_and_root_semantics(term: str) -> None:
    """AC-2: config guidance defines continuity, references, and hierarchy."""
    # Given the config command description
    # When its invariants and reference rows are searched
    text = _command_text("config")

    # Then the runtime semantics are stated
    assert term in text


@STUB
@pytest.mark.parametrize(
    "term",
    ["tracks", "[x]", "@descendants", "inherit", "--keep", "depends_on", "exit 2"],
)
def test_contracts_reference_defines_keys_roots_and_keep(term: str) -> None:
    """AC-3: contracts guidance defines metadata keys, roots, and `--keep`."""
    # Given the contracts command description
    # When its invariants and reference rows are searched
    text = _command_text("contracts")

    # Then each key and command boundary is defined
    assert term in text


@STUB
@pytest.mark.parametrize(
    "term", ["[contract]", "[actions]", "stage preset", "[templates.kinds."]
)
def test_templates_reference_defines_tables_and_kind_resolution(term: str) -> None:
    """AC-4: templates guidance defines metadata tables and kind resolution."""
    # Given the templates command description
    # When its invariants and reference rows are searched
    text = _command_text("templates")

    # Then the tables and the entry-template lookup are defined
    assert term in text


@STUB
@pytest.mark.parametrize(
    "term",
    ["anywhere inside", "<CODE>-<name>.md", "root_independent", "rule_presets"],
)
def test_rules_reference_clarifies_discovery_naming_and_root_binding(term: str) -> None:
    """AC-5: rules guidance defines discovery, naming, and root reachability."""
    # Given the rules command description
    # When its invariants and reference rows are searched
    text = _command_text("rules")

    # Then discovery, naming, and binding are stated
    assert term in text


@STUB
@pytest.mark.parametrize(
    "term",
    [
        "comma-separated",
        "fold block",
        "fold body",
        "stdin",
        "check --require",
        "unknown config names",
    ],
)
def test_trailers_reference_separates_write_fold_and_check(term: str) -> None:
    """AC-6: trailers guidance separates writing, folding, and checking."""
    # Given the trailers command description
    # When its invariants and reference rows are searched
    text = _command_text("trailers")

    # Then each boundary is stated
    assert term in text
