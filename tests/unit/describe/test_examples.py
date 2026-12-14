# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe.examples` and `--example` (AC-1..AC-3)."""

import json

import pytest

from wio.describe import (
    describe_command,
    describe_engine,
    registered_commands,
    render_command_json,
    render_engine_json,
)
from wio.describe.examples import (
    DescribeExample,
    ExampleFile,
    command_examples,
    examples_payload,
    render_examples_text,
)
from wio.errors import WioError


def test_engine_examples_include_end_to_end_files_commands_and_trailers() -> None:
    """AC-1: `engine_examples` gives config, template, contract, ruleset, and rule."""
    # Given the engine-level describe example boundary
    pytest.skip("Stub: pending g1ar6y implementation")

    # When engine_examples() is queried
    # Then it returns deterministic examples with config, template, contract,
    # ruleset, rule files, sample commands, and Wio-* trailers


@pytest.mark.parametrize("command", registered_commands())
def test_command_examples_cover_every_registered_command(command: str) -> None:
    """AC-2: `command_examples` returns valid examples referencing `wio <command>`."""
    # Given a registered command name
    del command
    pytest.skip("Stub: pending g1ar6y implementation")

    # When command_examples(command) is queried
    # Then it returns non-empty deterministic examples referencing its forms


def test_command_examples_raises_wio_error_for_unknown_command() -> None:
    """AC-2: `command_examples('bogus')` raises `WioError` naming valid commands."""
    # Given an unregistered command name
    unknown = "bogus"

    # When command_examples("bogus") is called
    with pytest.raises(WioError) as exc_info:
        command_examples(unknown)

    # Then WioError is raised naming "bogus" and valid commands
    message = str(exc_info.value)
    assert "bogus" in message
    for name in registered_commands():
        assert name in message


def test_render_examples_text_formats_labeled_file_fenced_blocks() -> None:
    """AC-1/AC-2: `render_examples_text` formats `File: <path>` fenced blocks."""
    # Given deterministic DescribeExample entries (including nested backticks
    # and an example with no commands)
    examples = (
        DescribeExample(
            title="Minimal setup",
            commands=("wio config check",),
            files=(
                ExampleFile(path=".agents/wio/config.toml", content="[gates]\n"),
                ExampleFile(
                    path=".agents/wio/templates/feature.md",
                    content="```toml\nid = 'abc123'\n```\n",
                ),
            ),
        ),
        DescribeExample(
            title="Files only",
            commands=(),
            files=(ExampleFile(path="README.txt", content="hello\n"),),
        ),
    )

    # When rendered to text
    rendered = render_examples_text(examples)
    empty = render_examples_text(())

    # Then each file renders as a `File: <path>` labeled fenced block
    assert empty == ""
    assert rendered.endswith("\n")
    assert not rendered.endswith("\n\n")
    assert "Minimal setup" in rendered
    assert "wio config check" in rendered
    assert "Files only\n\nFile: README.txt\n```\nhello\n```" in rendered
    assert "File: .agents/wio/config.toml\n```toml\n[gates]\n```" in rendered
    assert (
        "File: .agents/wio/templates/feature.md\n````markdown\n"
        "```toml\nid = 'abc123'\n```\n````"
    ) in rendered


def test_examples_payload_matches_json_schema_only_when_requested() -> None:
    """AC-3: plain `--json` omits `examples`; `--example --json` includes schema."""
    # Given engine and command descriptions with and without examples
    engine = describe_engine()
    cmd = describe_command("config")
    sample = (
        DescribeExample(
            title="Sample",
            commands=("wio config check",),
            files=(ExampleFile(".agents/wio/config.toml", "[gates]\n"),),
        ),
    )

    # When rendered as JSON
    plain_engine = json.loads(render_engine_json(engine))
    with_examples_engine = json.loads(render_engine_json(engine, sample))
    plain_cmd = json.loads(render_command_json(cmd))
    with_examples_cmd = json.loads(render_command_json(cmd, sample))

    # Then plain JSON omits "examples" and --example JSON includes a non-empty
    # list of title, commands, and files objects
    assert "examples" not in plain_engine
    assert "examples" not in plain_cmd
    expected = examples_payload(sample)
    assert with_examples_engine["examples"] == expected
    assert with_examples_cmd["examples"] == expected
    assert expected == [
        {
            "title": "Sample",
            "commands": ["wio config check"],
            "files": [{"path": ".agents/wio/config.toml", "content": "[gates]\n"}],
        }
    ]
