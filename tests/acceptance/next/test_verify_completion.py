# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for verifying action completion on a git ref."""

import pytest


@pytest.mark.skip(reason="Completion ref verification is wired in the next stage.")
def test_action_declares_completion_ref() -> None:
    """Actions accept valid fully qualified refs and reject invalid ones."""
    # Given a config with valid and invalid completion_ref declarations
    # When config check and config show --json run
    # Then valid refs are accepted and shown, and invalid ones are rejected


@pytest.mark.skip(reason="Completion ref verification is wired in the next stage.")
def test_landing_requires_matching_effective_records_on_both_histories() -> None:
    """Completion verification distinguishes all five landing outcomes."""
    # Given local and ref histories for incomplete, zero-record, pending, landed runs
    # When evaluate_action_completion runs for the action
    # Then it returns the first matching outcome from the contract table


@pytest.mark.skip(reason="Completion ref verification is wired in the next stage.")
def test_unreadable_ref_yields_ref_unavailable() -> None:
    """An absent ref yields ref_unavailable while keeping local_complete True."""
    # Given a locally complete action with effective records and an unfetched ref
    # When evaluate_action_completion runs for the action
    # Then outcome is ref_unavailable and local_complete is True
