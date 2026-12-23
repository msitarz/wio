# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe.examples` and `--example` (AC-1..AC-3)."""

import json

import pytest

from wio.describe import (
    describe_command,
    describe_engine,
    registered_commands,
    render_command_json,
    render_command_text,
    render_engine_json,
    render_engine_text,
)
from wio.describe.examples import (
    DescribeExample,
    ExampleFile,
    command_examples,
    engine_examples,
    examples_payload,
    render_examples_text,
)
from wio.errors import WioError


def _assert_rendered_examples(
    examples: tuple[DescribeExample, ...],
    text: str,
    payload: dict[str, object],
) -> None:
    """Verify rendered `File: <path>` blocks and JSON `examples` schema."""
    for file in (file for ex in examples for file in ex.files):
        assert f"File: {file.path}" in text
    assert payload["examples"] == examples_payload(examples)


def _assert_command_forms_covered(
    command: str,
    commands: list[str],
) -> None:
    """Verify every documented form prefix for `command` appears in `commands`."""
    desc = describe_command(command)
    for form in desc.forms:
        prefix = " ".join(token for token in form.usage.split() if token[0].isalpha())
        assert any(prefix in cmd for cmd in commands), (command, prefix)


def _assert_end_to_end_files_present(examples: tuple[DescribeExample, ...]) -> None:
    """Verify config, template, contract, ruleset, and rule files exist."""
    paths = {file.path for example in examples for file in example.files}
    expected = {
        ".agents/wio/config.toml",
        ".agents/wio/templates/feature.leaf.md",
        ".agents/wio/works/sample/README.md",
        ".agents/wio/rules/demo/ruleset.toml",
        ".agents/wio/rules/demo/DOC001-describe-the-work.md",
    }
    assert expected <= paths


def test_engine_examples_include_end_to_end_files_commands_and_trailers() -> None:
    """AC-1: `engine_examples` gives config, template, contract, ruleset, and rule."""
    # Given the engine-level describe example boundary
    engine = describe_engine()

    # When engine_examples() is queried twice and rendered in text and JSON
    first = engine_examples()
    second = engine_examples()
    text = render_engine_text(engine, first)
    payload = json.loads(render_engine_json(engine, first))

    # Then it returns deterministic examples with config, template, contract,
    # ruleset, rule files, sample commands, and Wio-* trailers
    assert first
    assert first == second
    _assert_end_to_end_files_present(first)
    joined_commands = "\n".join(cmd for ex in first for cmd in ex.commands)
    assert "Wio-Work: none" in joined_commands
    assert "Wio-Work:" in joined_commands
    assert "wio check" in joined_commands
    assert "wio lock" in joined_commands
    assert joined_commands.index("wio lock") < joined_commands.index("wio check")
    assert "wio contracts new" in joined_commands
    assert (
        "trailers=$(wio trailers aaa111 deliver review --result pass" in joined_commands
    )
    assert (
        'git commit --allow-empty -m "chore: review sample" -m "$trailers"'
        in joined_commands
    )
    assert "git rm .agents/wio/works/sample/README.md" in joined_commands
    assert "wio next" in joined_commands
    assert "wio trailers check" in joined_commands
    assert "Wio-Pipeline: implement, review" in joined_commands
    assert '-m "$(wio trailers none)"' in joined_commands
    _assert_rendered_examples(first, text, payload)


def test_config_example_includes_human_gate_and_harness_override_snippet() -> None:
    """`config --example` shows `judge = "human"` and per-harness stage overrides."""
    # Given the registered `config` command examples
    # When querying command_examples("config")
    examples = command_examples("config")
    content = "\n".join(file.content for ex in examples for file in ex.files)

    # Then the snippet illustrates both human gates and per-harness overrides
    assert 'judge = "human"' in content
    assert "roots = []" in content
    assert "[stages.review.harnesses.antigravity]" in content


@pytest.mark.parametrize("command", ["next", "trailers"])
def test_inline_examples_fit_within_default_harness_threshold(command: str) -> None:
    """`next` and `trailers` `--example` outputs stay under the 4096-byte default."""
    # Given a command descriptor and its examples
    desc = describe_command(command)
    examples = command_examples(command)

    # When rendered to text
    rendered = render_command_text(desc, examples)

    # Then UTF-8 byte length does not exceed the 4096-byte harness threshold
    assert len(rendered.encode("utf-8")) <= 4096


def test_trailers_json_example_allows_envelope_spill_above_text_budget() -> None:
    """`trailers --example --json` may spill above 4096 B from JSON key overhead."""
    # Given the `trailers` command descriptor and its examples
    desc = describe_command("trailers")
    examples = command_examples("trailers")

    # When rendered as plain text and single-line JSON
    text_bytes = len(render_command_text(desc, examples).encode("utf-8"))
    json_bytes = len(render_command_json(desc, examples).encode("utf-8"))

    # Then text stays within 4096 B and JSON overhead stays bounded instead of
    # trimming invariants to fit the text budget
    assert text_bytes <= 4096
    assert json_bytes - text_bytes <= 700


def test_trailers_and_contracts_examples_cover_ref_range_and_contract_commit() -> None:
    """`trailers` shows `--ref-range` and `contracts` commits with `trailers none`."""
    # Given the registered `trailers` and `contracts` examples
    trailer_cmds = "\n".join(
        c for ex in command_examples("trailers") for c in ex.commands
    )
    contract_cmds = "\n".join(
        c for ex in command_examples("contracts") for c in ex.commands
    )

    # When inspecting their command lists
    # Then `--ref-range` and committing a new contract are both demonstrated
    assert "--ref-range main..HEAD" in trailer_cmds
    assert "wio trailers none" in contract_cmds


@pytest.mark.parametrize("command", registered_commands())
def test_command_examples_cover_every_registered_command(command: str) -> None:
    """AC-2: `command_examples` returns valid examples referencing `wio <command>`."""
    # Given a registered command name and its live CommandDescription
    desc = describe_command(command)

    # When command_examples(command) is queried twice and rendered
    first = command_examples(command)
    second = command_examples(command)
    text = render_command_text(desc, first)
    payload = json.loads(render_command_json(desc, first))

    # Then it returns non-empty deterministic examples referencing its forms
    assert first
    assert first == second
    assert all(ex.title for ex in first)
    all_commands = [cmd for ex in first for cmd in ex.commands]
    assert all_commands
    assert all(f"wio {command}" in cmd for cmd in all_commands)
    _assert_command_forms_covered(command, all_commands)
    assert "Examples:" in text
    _assert_rendered_examples(first, text, payload)


def test_init_command_examples_include_skill_and_symlink_flags() -> None:
    """AC-6: `wio describe init --example` includes default, opt-out, and symlink."""
    # Given the registered `init` command examples
    # When querying command_examples("init")
    examples = command_examples("init")
    commands = {cmd for ex in examples for cmd in ex.commands}

    # Then default, --no-skills, and --skills-symlink-claude invocations are shown
    assert {
        "wio init",
        "wio init --no-skills",
        "wio init --skills-symlink-claude",
    } <= commands


@pytest.mark.parametrize(
    "command",
    [name for name in registered_commands() if name not in {"describe", "init"}],
)
def test_command_examples_reference_engine_scaffold_without_duplicating_config(
    command: str,
) -> None:
    """Point subcommand examples at `wio describe --example` instead of duplicating."""
    # Given a registered subcommand that operates on a wio project scaffold
    # When its examples are queried
    examples = command_examples(command)
    paths = {file.path for ex in examples for file in ex.files}

    # Then it points to `wio describe --example` and omits the shared config/contract
    assert all("wio describe --example" in ex.title for ex in examples)
    assert ".agents/wio/config.toml" not in paths
    assert ".agents/wio/works/sample/README.md" not in paths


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
