# SPDX-License-Identifier: Apache-2.0
"""Unit tests for pure human approval gate guidance in `wio.context`."""

from dataclasses import dataclass

import pytest

from wio.context.guidance import stage_guidance
from wio.models.config import Config, Stage
from wio.models.frozen import freeze


@dataclass(frozen=True)
class _FakeSettings:
    """In-memory `Settings` double."""

    config: Config

    def load(self) -> Config:
        """Return the configured `Config`."""
        return self.config


@pytest.mark.xfail(strict=True, raises=ValueError)
def test_stage_guidance_renders_pure_human_gate_without_goal_or_skill() -> None:
    """AC-2: `stage_guidance` succeeds on a pure `judge = "human"` gate."""
    # Given a config with a pure human approval gate (no goal, no skill)
    config = Config(
        stages=freeze({"confirm": Stage(gate=True, judge="human")}),
    )

    # When stage guidance is built
    text = stage_guidance(_FakeSettings(config), "confirm", None)

    # Then human confirmation guidance is returned without raising
    assert "human" in text.lower()
