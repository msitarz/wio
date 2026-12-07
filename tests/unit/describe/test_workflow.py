# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe` workflow overview and command invariants."""

from dataclasses import FrozenInstanceError, asdict

import pytest

from wio.describe import EngineDescription, WorkflowStep, describe_engine


def test_engine_description_workflow_defaults_to_empty_and_is_frozen() -> None:
    """`EngineDescription.workflow` defaults to `()` and holds frozen steps."""
    # Given a custom WorkflowStep and the live engine description
    engine = describe_engine()
    step = WorkflowStep(name="Bootstrap", summary="Initialize config with wio init.")

    # When constructing an EngineDescription with default and explicit workflow
    with_default = EngineDescription(
        version=engine.version,
        summary=engine.summary,
        exit_codes=engine.exit_codes,
        concepts=engine.concepts,
        commands=engine.commands,
    )
    with_workflow = EngineDescription(
        version=engine.version,
        summary=engine.summary,
        exit_codes=engine.exit_codes,
        concepts=engine.concepts,
        commands=engine.commands,
        workflow=(step,),
    )

    # Then default is (), registry populates workflow, and steps are frozen
    assert with_default.workflow == ()
    assert engine.workflow
    assert with_workflow.workflow == (step,)
    assert asdict(with_workflow)["workflow"] == (
        {"name": "Bootstrap", "summary": "Initialize config with wio init."},
    )
    with pytest.raises(FrozenInstanceError):
        step.name = "Mutated"  # type: ignore[misc]


@pytest.mark.skip(reason="Stub for y89xkf AC-1 implementation")
def test_describe_engine_concepts_define_action_and_stage_accurately() -> None:
    """AC-1: Action and Stage concepts match config and next-state semantics."""
    # Given the live engine description
    # When inspecting concepts for Action and Stage
    # Then Action states actions are project-configured and Stage covers gate rules


@pytest.mark.skip(reason="Stub for y89xkf AC-2 implementation")
def test_describe_engine_workflow_covers_bootstrap_loop_boundaries_and_gates() -> None:
    """AC-2: Engine overview workflow covers bootstrap, loop, boundaries, and gates."""
    # Given the live engine description
    # When inspecting engine.workflow
    # Then it covers bootstrap, runtime loop, state boundaries, and gates/reviews


@pytest.mark.skip(reason="Stub for y89xkf AC-3 implementation")
def test_describe_command_invariants_cover_workflow_commands() -> None:
    """AC-3: Command invariants cover init, next, context, log, trailers, and lock."""
    # Given the command descriptor registry
    # When describing init, next, context, log, trailers, and lock
    # Then each command's invariants match live behavioral semantics
