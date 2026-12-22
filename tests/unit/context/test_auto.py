# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `WIO_AUTO` handling in `wio.context` (AC-1, AC-3)."""

from pathlib import Path

import pytest

from tests.fakes import FakeEnvironment
from tests.unit.context.fakes import SelectionFake
from tests.unit.context.test_composition import _wire
from tests.unit.context.test_human_gate import _FakeSettings
from wio.context.guidance import stage_guidance
from wio.errors import WioError
from wio.models.config import Config, Stage
from wio.models.frozen import freeze
from wio.models.skill import FoundSkill


def test_stage_guidance_notes_wio_auto_on_human_gate() -> None:
    """AC-3: pure human-gate guidance notes active WIO_AUTO bypass when auto=True."""
    # Given a pure judge = "human" stage
    config = Config(stages=freeze({"confirm": Stage(gate=True, judge="human")}))
    settings = _FakeSettings(config)

    # When stage_guidance builds guidance for auto=True, fallback, and live target
    auto_text = stage_guidance(settings, "confirm", None, auto=True)
    manual_text = stage_guidance(settings, "confirm", None, auto=False)
    live_text = stage_guidance(
        settings, "confirm", None, auto=False, work_id="k3m9xq", action="deliver"
    )

    # Then auto=True notes WIO_AUTO bypass without --judge human, while
    # auto=False preserves placeholder fallback and interpolates live target
    assert "WIO_AUTO" in auto_text
    assert "bypass" in auto_text.lower()
    assert "--judge human" not in auto_text
    assert manual_text == (
        "Human approval gate. Ask the driver to confirm and record the "
        "result with `wio trailers <work> <action> <stage> --result <r> "
        "--judge human`."
    )
    assert live_text == (
        "Human approval gate. Ask the driver to confirm and record the "
        "result with `wio trailers k3m9xq deliver confirm --result <r> "
        "--judge human`."
    )


def test_stage_guidance_unchanged_for_non_human_stages_when_auto() -> None:
    """AC-3: goal and skill stage guidance is unchanged when auto=True."""
    # Given goal and skill stages
    config = Config(
        stages=freeze(
            {"work": Stage(goal="Do the work."), "define": Stage(skill="demo")}
        )
    )
    settings = _FakeSettings(config)
    skill = FoundSkill(".agents/skills/demo", "a" * 64)

    # When stage_guidance runs with auto=False and auto=True
    goal_off = stage_guidance(settings, "work", None, auto=False)
    goal_on = stage_guidance(settings, "work", None, auto=True)
    skill_off = stage_guidance(settings, "define", skill, auto=False)
    skill_on = stage_guidance(settings, "define", skill, auto=True)

    # Then both outputs are identical regardless of auto
    assert goal_on == goal_off == "Do the work."
    assert skill_on == skill_off


def test_composition_validates_wio_auto_for_any_stage() -> None:
    """AC-1: Composition validates WIO_AUTO via Environment for any stage."""
    # Given a Composition wired with an Environment holding an invalid WIO_AUTO
    composer = _wire(
        SelectionFake({}),
        Stage(goal="Non-human stage."),
        environment=FakeEnvironment(Path(), {"WIO_AUTO": "invalid"}),
    )

    # When compose runs on a non-human stage
    # Then WioError is raised naming WIO_AUTO
    with pytest.raises(WioError, match="WIO_AUTO"):
        composer.compose("k3m9xq", "deliver", "review")


def test_composition_updates_bundle_size_and_id_for_wio_auto_human_gate() -> None:
    """AC-3: Composition renders WIO_AUTO human-gate guidance and updates size/id."""
    # Given a pure human gate composed with WIO_AUTO disabled and enabled
    human_stage = Stage(gate=True, judge="human")
    off_composer = _wire(
        SelectionFake({}),
        human_stage,
        environment=FakeEnvironment(Path(), {}),
    )
    on_composer = _wire(
        SelectionFake({}),
        human_stage,
        environment=FakeEnvironment(Path(), {"WIO_AUTO": "on"}),
    )

    # When each bundle is composed
    off_bundle = off_composer.compose("k3m9xq", "deliver", "review")
    on_bundle = on_composer.compose("k3m9xq", "deliver", "review")

    # Then the WIO_AUTO bundle reports bypass, omits --judge human, and updates id/size
    assert "WIO_AUTO" in on_bundle.text
    assert "--judge human" not in on_bundle.text
    assert "--judge human" in off_bundle.text
    assert on_bundle.id != off_bundle.id
    assert on_bundle.size != off_bundle.size
