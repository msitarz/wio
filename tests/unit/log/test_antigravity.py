# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the built-in `antigravity` harness (`gekc3y`)."""

from pathlib import Path

from tests.fakes import FakeEnvironment
from tests.unit.fakes import FakeStdio
from wio.log.identify import SessionIdentity, identify
from wio.models.config import Harness, Log
from wio.models.frozen import freeze


def _identify(variables: dict[str, str], log: Log | None = None) -> SessionIdentity:
    """Resolve session identity against an in-memory environment.

    Args:
        variables: Environment variables exposed to session identification.
        log: Optional effective log configuration, defaulting to `Log()`.

    Returns:
        The resolved `SessionIdentity`.
    """
    return identify(log or Log(), FakeEnvironment(Path(), variables), FakeStdio())


def test_builtin_harnesses_keep_order_and_existing_definitions() -> None:
    """Constraints: `antigravity` precedes existing harnesses cleanly."""
    # Given the default Log configuration.
    log = Log()

    # When the built-in harness mapping is inspected.
    harnesses = log.harnesses

    # Then `antigravity` comes first alphabetically and existing harnesses stay intact.
    assert tuple(harnesses) == ("antigravity", "claude-code", "codex")
    assert harnesses["antigravity"] == Harness(
        session=("ANTIGRAVITY_CONVERSATION_ID",),
        parent=("ANTIGRAVITY_ROOT_CONVERSATION_ID",),
    )
    assert harnesses["claude-code"] == Harness(session=("CLAUDE_CODE_SESSION_ID",))
    assert harnesses["codex"] == Harness(
        session=("CODEX_THREAD_ID", "CODEX_SESSION_ID"),
        parent=("CODEX_SESSION_ID",),
    )


def test_antigravity_top_level_conversation_identifies_session() -> None:
    """AC-1: `ANTIGRAVITY_CONVERSATION_ID` alone identifies `antigravity`."""
    # Given only ANTIGRAVITY_CONVERSATION_ID set to "c1".
    variables = {"ANTIGRAVITY_CONVERSATION_ID": "c1"}

    # When session identification runs.
    identity = _identify(variables)

    # Then `antigravity` is selected with session "c1" and no parent.
    assert identity == SessionIdentity(
        "antigravity", "c1", None, ("antigravity",), variables
    )


def test_antigravity_config_override_replaces_builtin() -> None:
    """AC-1: `[log.harnesses.antigravity]` replaces the built-in definition."""
    # Given an overridden antigravity harness using CUSTOM_AGY_ID and empty parent.
    log = Log(
        harnesses=freeze(
            Log().harnesses | {"antigravity": Harness(("CUSTOM_AGY_ID",))}
        ),
    )

    # When identifying with CUSTOM_AGY_ID="c9" or ANTIGRAVITY_CONVERSATION_ID="c1".
    custom = _identify({"CUSTOM_AGY_ID": "c9"}, log)
    ambient = _identify({"ANTIGRAVITY_CONVERSATION_ID": "c1"}, log)

    # Then CUSTOM_AGY_ID matches and ANTIGRAVITY_CONVERSATION_ID alone does not.
    assert custom == SessionIdentity(
        "antigravity", "c9", None, ("antigravity",), {"CUSTOM_AGY_ID": "c9"}
    )
    assert ambient == SessionIdentity(None, None, None, (), {})


def test_antigravity_multi_harness_preference_and_ordering() -> None:
    """AC-1: multi-harness matches follow alphabetical order and preference rules."""
    # Given ANTIGRAVITY_CONVERSATION_ID="c1" and CLAUDE_CODE_SESSION_ID="s1".
    variables = {"ANTIGRAVITY_CONVERSATION_ID": "c1", "CLAUDE_CODE_SESSION_ID": "s1"}
    preferred = Log(prefer_harness=("antigravity",))

    # When identifying without preference, with prefer_harness, and with env override.
    unpreferred = _identify(variables)
    from_config = _identify(variables, preferred)
    from_env = _identify(
        variables | {"WIO_PREFER_HARNESS": "claude-code"},
        preferred,
    )

    # Then matches is ("antigravity", "claude-code") and preference selects the winner.
    assert unpreferred == SessionIdentity(
        None, None, None, ("antigravity", "claude-code"), variables
    )
    assert from_config == SessionIdentity(
        "antigravity", "c1", None, ("antigravity", "claude-code"), variables
    )
    assert from_env == SessionIdentity(
        "claude-code",
        "s1",
        None,
        ("antigravity", "claude-code"),
        variables | {"WIO_PREFER_HARNESS": "claude-code"},
    )


def test_antigravity_subagent_records_distinct_root_as_parent() -> None:
    """AC-2: distinct `ANTIGRAVITY_ROOT_CONVERSATION_ID` is recorded as `parent`."""
    # Given ANTIGRAVITY_CONVERSATION_ID="c2" and ANTIGRAVITY_ROOT_CONVERSATION_ID="c1".
    variables = {
        "ANTIGRAVITY_CONVERSATION_ID": "c2",
        "ANTIGRAVITY_ROOT_CONVERSATION_ID": "c1",
    }

    # When session identification runs.
    identity = _identify(variables)

    # Then `parent` is "c1" and both variables appear in `ids`.
    assert identity == SessionIdentity(
        "antigravity", "c2", "c1", ("antigravity",), variables
    )


def test_antigravity_equal_root_omits_parent() -> None:
    """AC-2: matching root and conversation ids leave `parent` as `None`."""
    # Given ANTIGRAVITY_CONVERSATION_ID="c1" and ANTIGRAVITY_ROOT_CONVERSATION_ID="c1".
    variables = {
        "ANTIGRAVITY_CONVERSATION_ID": "c1",
        "ANTIGRAVITY_ROOT_CONVERSATION_ID": "c1",
    }

    # When session identification runs.
    identity = _identify(variables)

    # Then `session` is "c1", `parent` is None, and root id stays in `ids`.
    assert identity == SessionIdentity(
        "antigravity", "c1", None, ("antigravity",), variables
    )


def test_antigravity_root_alone_does_not_match() -> None:
    """AC-2: `ANTIGRAVITY_ROOT_CONVERSATION_ID` alone does not match `antigravity`."""
    # Given only ANTIGRAVITY_ROOT_CONVERSATION_ID="c1" is set.
    variables = {"ANTIGRAVITY_ROOT_CONVERSATION_ID": "c1"}

    # When session identification runs.
    identity = _identify(variables)

    # Then `harness` is None, `matches` is (), and the root id is recorded in `ids`.
    assert identity == SessionIdentity(None, None, None, (), variables)
