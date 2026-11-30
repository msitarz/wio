# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `judge = "human"` stage validation in `wio.config`."""

import pytest

from wio.config import messages
from wio.config.shape import read_shape


@pytest.mark.xfail(strict=True, raises=AssertionError)
def test_pure_human_gate_passes_without_goal_or_skill() -> None:
    """AC-1: A `judge = "human"` gate passes with no `goal`, `skill`, or `fresh`."""
    # Given a config dict declaring a pure human approval gate
    data: dict[str, object] = {
        "stages": {"confirm": {"gate": True, "judge": "human"}},
    }

    # When shape validation runs
    shape = read_shape(data)

    # Then no diagnostics are reported
    assert shape.diagnostics == ()


@pytest.mark.xfail(strict=True, raises=AssertionError)
def test_human_gate_rejects_goal_skill_and_fresh_session() -> None:
    """AC-1: A `judge = "human"` gate errors on `goal`, `skill`, or `fresh`."""
    # Given a human gate setting goal, skill, and session = "fresh"
    data: dict[str, object] = {
        "stages": {
            "confirm": {
                "gate": True,
                "judge": "human",
                "goal": "Ask",
                "skill": "s",
                "session": "fresh",
            }
        }
    }

    # When shape validation runs
    shape = read_shape(data)

    # Then errors are reported for goal, skill, and session
    paths = {d.where for d in shape.diagnostics}
    assert "stages.confirm.goal" in paths
    assert "stages.confirm.skill" in paths
    assert "stages.confirm.session" in paths


@pytest.mark.xfail(strict=True, raises=NotImplementedError)
def test_human_gate_messages_explain_disallowed_fields() -> None:
    """Message builders describe disallowed fields and fresh sessions."""
    # Given human gate message builders
    # When called for goal and fresh session
    goal_msg = messages.human_gate_field("goal")
    session_msg = messages.human_gate_fresh_session()

    # Then both explain the restriction
    assert "goal" in goal_msg
    assert "fresh" in session_msg
