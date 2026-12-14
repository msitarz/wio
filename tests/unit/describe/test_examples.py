# SPDX-License-Identifier: Apache-2.0
"""Unit test stubs for `wio.describe.examples` and `--example` (AC-1..AC-3)."""

import pytest

from wio.describe import registered_commands


def test_engine_examples_include_end_to_end_files_commands_and_trailers() -> None:
    """AC-1: `engine_examples` gives config, template, contract, ruleset, and rule."""
    # Given the engine-level describe example boundary
    pytest.skip("Stub: pending g1ar6y wiring/implementation")

    # When engine_examples() is queried
    # Then it returns deterministic examples with config, template, contract,
    # ruleset, rule files, sample commands, and Wio-* trailers


@pytest.mark.parametrize("command", registered_commands())
def test_command_examples_cover_every_registered_command(command: str) -> None:
    """AC-2: `command_examples` returns valid examples referencing `wio <command>`."""
    # Given a registered command name
    del command
    pytest.skip("Stub: pending g1ar6y wiring/implementation")

    # When command_examples(command) is queried
    # Then it returns non-empty deterministic examples referencing its forms


def test_command_examples_raises_wio_error_for_unknown_command() -> None:
    """AC-2: `command_examples('bogus')` raises `WioError` naming valid commands."""
    # Given an unregistered command name
    pytest.skip("Stub: pending g1ar6y wiring/implementation")

    # When command_examples("bogus") is called
    # Then WioError is raised naming "bogus" and valid commands


def test_render_examples_text_formats_labeled_file_fenced_blocks() -> None:
    """AC-1/AC-2: `render_examples_text` formats `File: <path>` fenced blocks."""
    # Given deterministic DescribeExample entries
    pytest.skip("Stub: pending g1ar6y wiring/implementation")

    # When rendered to text
    # Then each file renders as a `File: <path>` labeled fenced block


def test_examples_payload_matches_json_schema_only_when_requested() -> None:
    """AC-3: plain `--json` omits `examples`; `--example --json` includes schema."""
    # Given engine and command descriptions with and without examples
    pytest.skip("Stub: pending g1ar6y wiring/implementation")

    # When rendered as JSON
    # Then plain JSON omits "examples" and --example JSON includes a non-empty
    # list of title, commands, and files objects
