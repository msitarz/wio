# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `WIO_AUTO` human-gate bypass in `wio.next` (AC-1, AC-2)."""

from argparse import Namespace
from io import StringIO
from pathlib import Path

import pytest

from tests.fakes import FakeEnvironment
from tests.unit.next.test_command import _FakeSettings, _FakeStdio, _FakeWorks
from tests.unit.next.test_history import _FakeHistory
from wio.errors import WioError
from wio.models.config import Action, Config, Stage
from wio.models.frozen import freeze
from wio.next import NextCommand, WorkSummary, evaluate_next
from wio.next.history import EffectiveRecord


def _pipeline_config() -> Config:
    """Build a config with authoring, agent-gate, human-gate, and post-gate stages."""
    return Config(
        actions=freeze(
            {
                "define": Action(description="Define"),
                "deliver": Action(
                    after=("define", "@dependencies:deliver", "@descendants:deliver"),
                    description="Deliver",
                ),
            }
        ),
        stages=freeze(
            {
                "define": Stage(goal="Define"),
                "work": Stage(goal="Work"),
                "review": Stage(goal="Review", gate=True, session="fresh"),
                "confirm": Stage(gate=True, judge="human"),
                "finish": Stage(goal="Finish"),
            }
        ),
    )


def test_evaluate_next_bypasses_unconfirmed_human_gate_when_auto() -> None:
    """AC-2: unconfirmed human gates advance under auto=True and resurface off."""
    # Given a Work stopped at a judge = "human" gate before another stage
    cfg = _pipeline_config()
    work = WorkSummary(
        "aaa111", "Demo", None, (), freeze({"deliver": ("work", "confirm", "finish")})
    )
    records = (EffectiveRecord("c" * 40, "aaa111", "deliver", "work", None, "agent"),)

    # When evaluate_next runs with auto=False, then auto=True, then auto=False
    before = evaluate_next((work,), records, cfg, auto=False)[0]
    bypassed = evaluate_next((work,), records, cfg, auto=True)[0]
    after = evaluate_next((work,), records, cfg, auto=False)[0]

    # Then auto=False surfaces confirm, auto=True advances to finish without
    # losing cursor position, and auto=False resurfaces confirm on the same history
    assert (before.status, before.stage, before.judge) == ("ready", "confirm", "human")
    assert (bypassed.status, bypassed.action, bypassed.stage) == (
        "ready",
        "deliver",
        "finish",
    )
    assert (after.status, after.stage, after.judge) == ("ready", "confirm", "human")


def test_evaluate_next_bypasses_agent_passed_human_gate_and_reaches_done() -> None:
    """AC-2: human gate with agent pass record advances to done when auto=True."""
    # Given a Work whose terminal human gate only has an agent-judged pass record
    cfg = _pipeline_config()
    work = WorkSummary("aaa111", "Demo", None, (), freeze({"deliver": ("confirm",)}))
    records = (
        EffectiveRecord("c" * 40, "aaa111", "deliver", "confirm", "pass", "agent"),
    )

    # When evaluate_next runs with auto=False and auto=True
    gated = evaluate_next((work,), records, cfg, auto=False)[0]
    done = evaluate_next((work,), records, cfg, auto=True)[0]

    # Then auto=False requires human confirmation while auto=True marks it done
    assert (gated.status, gated.stage, gated.judge) == ("ready", "confirm", "human")
    assert (done.status, done.action, done.stage) == ("done", None, None)


def test_evaluate_next_auto_unblocks_dependency_and_descendant_works() -> None:
    """AC-2: bypassed human gate unblocks @dependencies and @descendants."""
    # Given a dependency Work, a child Work, and a parent Work waiting on both
    cfg = _pipeline_config()
    dep = WorkSummary("aaa111", "Dep", None, (), freeze({"deliver": ("confirm",)}))
    child = WorkSummary(
        "bbb222", "Child", "ccc333", (), freeze({"deliver": ("confirm",)})
    )
    parent = WorkSummary(
        "ccc333", "Parent", None, ("aaa111",), freeze({"deliver": ("work",)})
    )

    # When evaluate_next runs with auto=False and auto=True
    blocked = {
        s.work_id: s for s in evaluate_next((dep, child, parent), (), cfg, auto=False)
    }
    unblocked = {
        s.work_id: s for s in evaluate_next((dep, child, parent), (), cfg, auto=True)
    }

    # Then parent is blocked when auto=False and ready when auto=True
    assert blocked["ccc333"].status == "blocked"
    assert blocked["ccc333"].blocked_by == ("aaa111", "bbb222")
    assert unblocked["aaa111"].status == "done"
    assert unblocked["bbb222"].status == "done"
    assert (unblocked["ccc333"].status, unblocked["ccc333"].stage) == ("ready", "work")


@pytest.mark.parametrize("result", ["fail", "unknown"])
def test_evaluate_next_preserves_non_pass_human_and_agent_gates(result: str) -> None:
    """AC-2: explicit non-pass human records and agent gates remain enforced."""
    # Given a Work with a non-pass human gate record and a Work at an agent gate
    cfg = _pipeline_config()
    human_work = WorkSummary(
        "aaa111", "Human", None, (), freeze({"deliver": ("work", "confirm")})
    )
    first_human = WorkSummary(
        "bbb222", "First", None, (), freeze({"deliver": ("confirm",)})
    )
    agent_work = WorkSummary(
        "ccc333", "Agent", None, (), freeze({"deliver": ("work", "review")})
    )
    records = (
        EffectiveRecord("c" * 40, "aaa111", "deliver", "work", None, "agent"),
        EffectiveRecord("d" * 40, "aaa111", "deliver", "confirm", result, "human"),
        EffectiveRecord("e" * 40, "bbb222", "deliver", "confirm", result, "human"),
        EffectiveRecord("f" * 40, "ccc333", "deliver", "work", None, "agent"),
    )

    # When evaluate_next runs with auto=True
    steps = {
        s.work_id: s
        for s in evaluate_next(
            (human_work, first_human, agent_work), records, cfg, auto=True
        )
    }

    # Then non-pass human records trigger back-edges and agent gates stay pending
    assert (steps["aaa111"].status, steps["aaa111"].stage) == ("ready", "work")
    assert (steps["bbb222"].status, steps["bbb222"].stage) == ("ready", "confirm")
    assert (steps["ccc333"].status, steps["ccc333"].stage, steps["ccc333"].judge) == (
        "ready",
        "review",
        "agent",
    )


def test_next_command_validates_wio_auto_from_environment() -> None:
    """AC-1 and AC-2: NextCommand validates WIO_AUTO even before any human gate."""
    # Given a NextCommand with an invalid WIO_AUTO and no human-gate stage
    cfg = _pipeline_config()
    work = WorkSummary("aaa111", "Demo", None, (), freeze({"define": ("define",)}))
    bad_cmd = NextCommand(
        _FakeSettings(cfg),
        _FakeHistory(),
        _FakeWorks((work,)),
        FakeEnvironment(Path(), {"WIO_AUTO": "maybe"}),
    )

    # When NextCommand runs
    # Then WioError is raised naming WIO_AUTO
    with pytest.raises(WioError, match="WIO_AUTO"):
        bad_cmd.run(Namespace(work=None, json=False), _FakeStdio())


def test_next_command_bypasses_human_gate_when_wio_auto_enabled() -> None:
    """AC-2: NextCommand advances past unconfirmed human gates when WIO_AUTO is on."""
    # Given a NextCommand at a human gate with WIO_AUTO="yes"
    cfg = _pipeline_config()
    work = WorkSummary("aaa111", "Demo", None, (), freeze({"deliver": ("confirm",)}))
    cmd = NextCommand(
        _FakeSettings(cfg),
        _FakeHistory(),
        _FakeWorks((work,)),
        FakeEnvironment(Path(), {"WIO_AUTO": "yes"}),
    )
    stdio = _FakeStdio()

    # When `wio next aaa111` runs
    code = cmd.run(Namespace(work="aaa111", json=False), stdio)

    # Then it exits 0 and reports done
    assert code == 0
    assert isinstance(stdio.stdout, StringIO)
    assert "done" in stdio.stdout.getvalue().lower()
