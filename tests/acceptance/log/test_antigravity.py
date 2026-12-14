# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for the built-in `antigravity` harness (`gekc3y`)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox


@pytest.mark.channels(Channel.CLI)
def test_antigravity_top_level_session_records_event(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: top-level `agy` session records `antigravity` without `parent`."""
    # Given a reviewable Work and only ANTIGRAVITY_CONVERSATION_ID="c1" set.
    wio.fixture("trailers/command")
    sandbox.env["ANTIGRAVITY_CONVERSATION_ID"] = "c1"

    # When a command records a log event.
    pytest.skip("stubbed until implementation")

    # Then the event names harness "antigravity", session "c1", and no parent.


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_antigravity_listed_in_config_and_describe(wio: Wio) -> None:
    """AC-1: `antigravity` defaults appear in `config show` and `describe config`."""
    # Given a project config with no `[log.harnesses.antigravity]` override.
    wio.fixture("config/rich")

    # When `wio config show log.harnesses` and `wio describe config` run.
    pytest.skip("stubbed until implementation")

    # Then `antigravity` defaults and built-in harness list include `antigravity`.


@pytest.mark.channels(Channel.CLI)
def test_antigravity_config_override_replaces_builtin(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-1: `[log.harnesses.antigravity]` replaces the built-in mapping."""
    # Given a config overriding `antigravity` to `CUSTOM_AGY_ID` with empty `parent`.
    wio.fixture("trailers/command")
    sandbox.env["CUSTOM_AGY_ID"] = "c9"

    # When `wio config show log.harnesses` and a logged command run.
    pytest.skip("stubbed until implementation")

    # Then `CUSTOM_AGY_ID` matches and `ANTIGRAVITY_CONVERSATION_ID` alone does not.


@pytest.mark.channels(Channel.CLI)
def test_antigravity_multi_harness_resolution(wio: Wio, sandbox: Sandbox) -> None:
    """AC-1: `antigravity` and `claude-code` resolve via preference and env override."""
    # Given both ANTIGRAVITY_CONVERSATION_ID="c1" and CLAUDE_CODE_SESSION_ID="s1" set.
    wio.fixture("trailers/command")
    sandbox.env.update(
        ANTIGRAVITY_CONVERSATION_ID="c1",
        CLAUDE_CODE_SESSION_ID="s1",
    )

    # When recording without preference, with config preference, and with env override.
    pytest.skip("stubbed until implementation")

    # Then matches is ["antigravity", "claude-code"] and preference selects the winner.


@pytest.mark.channels(Channel.CLI)
def test_antigravity_subagent_records_root_as_parent(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-2: subagent records `ANTIGRAVITY_ROOT_CONVERSATION_ID` as `parent`."""
    # Given ANTIGRAVITY_CONVERSATION_ID="c2" and ANTIGRAVITY_ROOT_CONVERSATION_ID="c1".
    wio.fixture("trailers/command")
    sandbox.env.update(
        ANTIGRAVITY_CONVERSATION_ID="c2",
        ANTIGRAVITY_ROOT_CONVERSATION_ID="c1",
    )

    # When a command records a log event.
    pytest.skip("stubbed until implementation")

    # Then the event records harness "antigravity", session "c2", parent "c1", and ids.
