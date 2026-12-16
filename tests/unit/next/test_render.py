# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.next.render`."""

import json

from wio.next.render import render_step, render_steps
from wio.next.state import NextStep


def _ready_step(
    work_id: str = "aaa111",
    *,
    stage: str = "architecture",
    gate: bool = False,
    session: str = "any",
    judge: str | None = None,
) -> NextStep:
    """Build a ready `NextStep` fixture."""
    return NextStep(
        work_id=work_id,
        title="Sample Work",
        status="ready",
        action="deliver",
        stage=stage,
        gate=gate,
        session="fresh" if session == "fresh" else "any",
        judge="human" if judge == "human" else ("agent" if judge == "agent" else None),
        reason=f"Stage `{stage}` not yet recorded.",
        blocked_by=(),
    )


def test_render_steps_text_empty_reports_none_ready() -> None:
    """Rendering an empty list prints a clear no-work-ready message."""
    # Given no ready Works
    # When rendered as text
    text = render_steps(())

    # Then a single-newline message reports no Work is ready
    assert text.endswith("\n")
    assert not text.endswith("\n\n")
    assert "no" in text.lower()


def test_render_steps_text_includes_context_command_metadata_and_followup() -> None:
    """Ready steps text includes context command, fresh/human markers, and follow-up."""
    # Given a normal ready step and a fresh human-judged gate step
    steps = (
        _ready_step("aaa111"),
        _ready_step(
            "bbb222",
            stage="docs-review",
            gate=True,
            session="fresh",
            judge="human",
        ),
    )

    # When rendered as text
    text = render_steps(steps)

    # Then both commands, fresh/human indicators, and wio next follow-up appear
    assert "wio context aaa111 deliver architecture" in text
    assert "wio context bbb222 deliver docs-review" in text
    assert "fresh" in text
    assert "human" in text
    assert "wio next" in text


def test_render_steps_json_includes_all_contract_fields() -> None:
    """JSON array rendering emits all required fields and `[]` when empty."""
    # Given one ready step and an empty list
    step = _ready_step(
        "aaa111", stage="architecture-review", gate=True, session="fresh", judge="agent"
    )

    # When rendered as JSON
    empty_out = render_steps((), as_json=True)
    one_out = render_steps((step,), as_json=True)

    # Then empty is `[]` and non-empty carries all 12 contract fields
    assert json.loads(empty_out) == []
    item = json.loads(one_out)[0]
    assert set(item.keys()) == {
        "work_id",
        "title",
        "status",
        "action",
        "stage",
        "gate",
        "session",
        "judge",
        "reason",
        "blocked_by",
        "command",
        "follow_up",
    }
    assert item["command"] == "wio context aaa111 deliver architecture-review"
    assert "wio next" in item["follow_up"]


def test_render_step_text_and_json_for_blocked_and_done() -> None:
    """Single-step rendering handles blocked and done states cleanly."""
    # Given a blocked step and a done step
    blocked = NextStep(
        "aaa111",
        "Blocked",
        "blocked",
        "deliver",
        "architecture",
        gate=False,
        session="any",
        judge=None,
        reason="Blocked by bbb222.",
        blocked_by=("bbb222",),
    )
    done = NextStep(
        "ccc333",
        "Done",
        "done",
        None,
        None,
        None,
        None,
        None,
        "All actions complete.",
        (),
    )

    # When rendered as text and JSON
    blocked_text = render_step(blocked)
    done_json = json.loads(render_step(done, as_json=True))

    # Then blocked names its blocker and done has null command and follow_up
    assert "bbb222" in blocked_text
    assert done_json["status"] == "done"
    assert done_json["command"] is None
    assert done_json["follow_up"] is None


def test_render_is_byte_for_byte_deterministic() -> None:
    """C-3: Repeated rendering of identical steps produces identical bytes."""
    # Given a ready step
    step = _ready_step("aaa111", stage="architecture", gate=False, session="any")

    # When rendered twice as text and twice as JSON
    text_a = render_steps((step,))
    text_b = render_steps((step,))
    json_a = render_steps((step,), as_json=True)
    json_b = render_steps((step,), as_json=True)

    # Then both text and JSON outputs are byte-for-byte identical
    assert text_a == text_b
    assert json_a == json_b


def test_render_pure_human_gate_advises_driver_confirmation_in_current_session() -> (
    None
):
    """AC-2: Pure human gate (session='any', judge='human') advises confirmation."""
    # Given a pure human approval gate with session="any"
    step = _ready_step(
        "aaa111", stage="confirm-docs", gate=True, session="any", judge="human"
    )

    # When rendered as JSON
    item = json.loads(render_step(step, as_json=True))

    # Then session is "any", judge is "human", and follow-up asks the driver
    assert item["gate"] is True
    assert item["session"] == "any"
    assert item["judge"] == "human"
    assert "human driver" in item["follow_up"]
    assert "fresh" not in item["follow_up"]


def test_render_step_includes_next_metadata_when_present_and_omits_when_none() -> None:
    """AC-4 wiring: text and JSON render `next_metadata` only when present."""
    # Given a ready step with next_metadata and another without it
    from dataclasses import replace

    with_meta = replace(_ready_step("aaa111"), next_metadata="model=flash; read-only")
    without_meta = _ready_step("bbb222")

    # When rendered as text and JSON
    text_with = render_step(with_meta)
    text_without = render_step(without_meta)
    json_with = json.loads(render_step(with_meta, as_json=True))
    json_without = json.loads(render_step(without_meta, as_json=True))

    # Then next metadata appears in text/JSON only when non-None and no harness key
    assert "  next metadata: model=flash; read-only" in text_with.splitlines()
    assert "next metadata:" not in text_without
    assert json_with["next_metadata"] == "model=flash; read-only"
    assert "next_metadata" not in json_without
    assert "harness" not in json_with
