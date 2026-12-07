# SPDX-License-Identifier: Apache-2.0
"""Test stubs for `WIO_AUTO` handling in `wio.context` (AC-1, AC-3)."""

import pytest


@pytest.mark.skip(reason="pending implementation")
def test_stage_guidance_notes_wio_auto_on_human_gate() -> None:
    """AC-3: pure human-gate guidance notes active WIO_AUTO bypass when auto=True."""
    # Given a pure judge = "human" stage and auto=True
    # When stage_guidance builds the stage guidance
    # Then it notes WIO_AUTO bypass without instructing --judge human


@pytest.mark.skip(reason="pending implementation")
def test_composition_validates_wio_auto_for_any_stage() -> None:
    """AC-1: Composition validates WIO_AUTO via Environment for any stage."""
    # Given a Composition wired with an Environment holding an invalid WIO_AUTO
    # When compose runs on a non-human stage
    # Then WioError is raised
