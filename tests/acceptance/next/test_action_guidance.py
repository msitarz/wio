# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for action guidance in both forms of wio next."""

import pytest


@pytest.mark.skip(reason="Action guidance is wired in the next delivery stage.")
def test_ready_successor_shows_setup_and_both_handoffs() -> None:
    """A completed define handoff coexists with the delivery preview."""
    # Given completed define and a one-stage delivery with guidance
    # When both forms of next run in text and JSON modes
    # Then they show the prolog, the available define epilog, and the preview


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_action_guidance_config() -> None:
    """AC-1: Config exposes optional string guidance."""
    # Given a config with present, missing, or invalid guidance
    # When config check, list, and show run
    # Then configured strings survive and invalid types identify their key


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_ready_stages_show_the_action_prolog() -> None:
    """AC-2: Prologs accompany ready stages throughout an action."""
    # Given an action with a prolog
    # When its pipeline starts, reaches a fresh gate, or retries a stage
    # Then both forms of next show its setup before the context command


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_available_handoff_follows_effective_records() -> None:
    """AC-3: The latest effective action determines the available handoff."""
    # Given a completed action and a subsequent record
    # When the successor starts or a record becomes stale or reverted
    # Then advice reflects the effective history


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_handoff_keeps_blocked_and_done_works_visible() -> None:
    """AC-3: Both forms include a Work with an available handoff."""
    # Given a completed action with an epilog
    # When the Work is blocked, done, or retired
    # Then active Works show the handoff and retired Works are omitted


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_guidance_edits_only_change_advice() -> None:
    """AC-5: Editing guidance changes no history or readiness."""
    # Given a snapshot of next advice and repository state
    # When guidance changes and both forms of next run again
    # Then only the instruction fields change and advice is read-only


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_own_workflow_configures_guidance() -> None:
    """AC-6: wio gives setup and handoff guidance for define and deliver."""
    # Given the repository workflow config
    # When config show runs for both actions
    # Then worktree setup and the appropriate PR handoff are visible


@pytest.mark.skip(reason="Scenario specified for implementation.")
def test_retirement_follows_delivery_completion() -> None:
    """AC-7: Delivery previews handoff before retirement."""
    # Given either delivery preset and contracts selected for retirement
    # When docs-review passes or fails with automatic mode on or off
    # Then retirement occurs only at the successful completion boundary
