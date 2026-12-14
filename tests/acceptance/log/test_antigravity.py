# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for the built-in `antigravity` harness (`gekc3y`)."""

from json import loads
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox


def _append_review_event(
    wio: Wio,
    sandbox: Sandbox,
    variables: dict[str, str],
    extra_config: str = "",
) -> dict[str, object]:
    """Commit a reviewable fixture, run `wio trailers`, and return the logged event.

    Args:
        wio: Acceptance facade controlling the repository and CLI.
        sandbox: Isolated environment and Wio home directory.
        variables: Environment variables applied before running the logged command.
        extra_config: Optional TOML appended to `.agents/wio/config.toml`.

    Returns:
        Decoded JSON fields of the single appended event line.
    """
    wio.fixture("trailers/command")
    if extra_config:
        config_path = ".agents/wio/config.toml"
        existing = wio.read(config_path).decode("utf-8")
        wio.put(config_path, f"{existing}\n{extra_config}\n".encode())
    wio.commit("feat: prepare antigravity review fixture")
    sandbox.env.update(variables)
    wio_home = Path(sandbox.env["WIO_HOME"])
    wio_home.mkdir()
    result = wio.run(
        ["trailers", "k3m9xq", "deliver", "architecture-review", "--result", "pass"]
    )
    assert result.exit_code == 0, result.stderr
    (log_file,) = (wio_home / "log").glob("*/events.jsonl")
    (raw_line,) = log_file.read_bytes().splitlines()
    return loads(raw_line)


@pytest.mark.channels(Channel.CLI)
def test_antigravity_top_level_session_records_event(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: top-level `agy` session records `antigravity` without `parent`."""
    # Given only ANTIGRAVITY_CONVERSATION_ID="c1" set.
    variables = {"ANTIGRAVITY_CONVERSATION_ID": "c1"}

    # When a command records a log event.
    event = _append_review_event(wio, sandbox, variables)

    # Then the event names harness "antigravity", session "c1", and no parent.
    assert event["harness"] == "antigravity"
    assert event["session"] == "c1"
    assert "parent" not in event
    assert event["matches"] == ["antigravity"]
    assert event["ids"] == variables | {"WIO_HOME": sandbox.env["WIO_HOME"]}


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_antigravity_listed_in_config_and_describe(wio: Wio) -> None:
    """AC-1: `antigravity` defaults appear in `config show` and `describe config`."""
    # Given a project config with no `[log.harnesses.antigravity]` override.
    wio.fixture("config/rich")
    wio.put(".agents/wio/config.toml", b"")

    # When `wio config show log.harnesses` and `wio describe config` run.
    shown = wio.run(["config", "show", "log.harnesses"])
    described = wio.run(["describe", "config"])

    # Then `antigravity` defaults and built-in harness list include `antigravity`.
    assert shown.exit_code == 0, shown.stderr
    assert shown.lines[:2] == [
        (
            'log.harnesses.antigravity.parent = ["ANTIGRAVITY_ROOT_CONVERSATION_ID"]'
            "  # default"
        ),
        (
            'log.harnesses.antigravity.session = ["ANTIGRAVITY_CONVERSATION_ID"]'
            "  # default"
        ),
    ]
    assert described.exit_code == 0, described.stderr
    assert "built-in log harnesses (antigravity, claude-code, codex)" in (
        described.stdout
    )


@pytest.mark.channels(Channel.CLI)
def test_antigravity_config_override_replaces_builtin(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: `[log.harnesses.antigravity]` replaces the built-in mapping."""
    # Given a config overriding `antigravity` to `CUSTOM_AGY_ID` with empty `parent`.
    override = '[log.harnesses.antigravity]\nsession = ["CUSTOM_AGY_ID"]\nparent = []'

    # When `wio config show log.harnesses` and a logged command run.
    event = _append_review_event(wio, sandbox, {"CUSTOM_AGY_ID": "c9"}, override)
    shown = wio.run(["config", "show", "log.harnesses"])

    # Then `CUSTOM_AGY_ID` matches and config show reflects the override.
    assert shown.exit_code == 0, shown.stderr
    assert "log.harnesses.antigravity.parent = []  # file" in shown.lines
    assert 'log.harnesses.antigravity.session = ["CUSTOM_AGY_ID"]  # file' in (
        shown.lines
    )
    assert event["harness"] == "antigravity"
    assert event["session"] == "c9"
    assert "parent" not in event


@pytest.mark.channels(Channel.CLI)
def test_antigravity_override_ignores_default_env_var(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: overridden `antigravity` ignores `ANTIGRAVITY_CONVERSATION_ID`."""
    # Given `[log.harnesses.antigravity]` replaced and only default env var set.
    override = '[log.harnesses.antigravity]\nsession = ["CUSTOM_AGY_ID"]\nparent = []'

    # When a command records a log event.
    event = _append_review_event(
        wio, sandbox, {"ANTIGRAVITY_CONVERSATION_ID": "c1"}, override
    )

    # Then `antigravity` does not match.
    assert {"harness", "session", "parent", "matches"}.isdisjoint(event)


@pytest.mark.channels(Channel.CLI)
@pytest.mark.parametrize(
    ("extra_config", "extra_env", "expected_harness", "expected_session"),
    [
        ("", {}, None, None),
        ('[log]\nprefer_harness = ["antigravity"]', {}, "antigravity", "c1"),
        (
            '[log]\nprefer_harness = ["antigravity"]',
            {"WIO_PREFER_HARNESS": "claude-code"},
            "claude-code",
            "s1",
        ),
    ],
    ids=["no-preference", "config-preference", "env-override"],
)
def test_antigravity_multi_harness_resolution(
    wio: Wio,
    sandbox: Sandbox,
    extra_config: str,
    extra_env: dict[str, str],
    expected_harness: str | None,
    expected_session: str | None,
) -> None:
    """AC-1: `antigravity` and `claude-code` resolve via preference and env override."""
    # Given both ANTIGRAVITY_CONVERSATION_ID="c1" and CLAUDE_CODE_SESSION_ID="s1" set.
    variables = {
        "ANTIGRAVITY_CONVERSATION_ID": "c1",
        "CLAUDE_CODE_SESSION_ID": "s1",
    } | extra_env

    # When recording under the configured preference and optional env override.
    event = _append_review_event(wio, sandbox, variables, extra_config)

    # Then matches is ["antigravity", "claude-code"] and preference selects the winner.
    assert event["matches"] == ["antigravity", "claude-code"]
    assert event.get("harness") == expected_harness
    assert event.get("session") == expected_session


@pytest.mark.channels(Channel.CLI)
def test_antigravity_subagent_records_root_as_parent(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-2: subagent records `ANTIGRAVITY_ROOT_CONVERSATION_ID` as `parent`."""
    # Given ANTIGRAVITY_CONVERSATION_ID="c2" and ANTIGRAVITY_ROOT_CONVERSATION_ID="c1".
    variables = {
        "ANTIGRAVITY_CONVERSATION_ID": "c2",
        "ANTIGRAVITY_ROOT_CONVERSATION_ID": "c1",
    }

    # When a command records a log event.
    event = _append_review_event(wio, sandbox, variables)

    # Then the event records harness "antigravity", session "c2", parent "c1", and ids.
    assert event["harness"] == "antigravity"
    assert event["session"] == "c2"
    assert event["parent"] == "c1"
    assert event["matches"] == ["antigravity"]
    assert event["ids"] == variables | {"WIO_HOME": sandbox.env["WIO_HOME"]}
