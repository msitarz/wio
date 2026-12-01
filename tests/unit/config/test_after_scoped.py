# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scoped `@dependencies:` and `@descendants:` entries in `after`."""

import pytest

_SKIP = pytest.mark.skip(reason="architecture stub: pending implementation")


@_SKIP
def test_accepts_valid_scoped_after_references() -> None:
    """AC-1: valid `@dependencies:<action>` and `@descendants:<action>` pass check."""
    # Given deliver with after = ["define", "@dependencies:deliver",
    # "@descendants:deliver"]
    # When check_actions runs
    # Then no diagnostics are produced


@_SKIP
def test_rejects_unknown_at_prefix_in_after() -> None:
    """AC-1: an unknown `@` prefix in `after` produces an error naming the entry."""
    # Given a config where after contains "@siblings:deliver"
    # When check_actions runs
    # Then an error diagnostic is returned naming "@siblings:deliver"


@_SKIP
def test_rejects_empty_action_name_in_scoped_after() -> None:
    """AC-1: a scoped `after` entry with an empty action name produces an error."""
    # Given a config where after contains "@dependencies:" or "@descendants:"
    # When check_actions runs
    # Then an error diagnostic is returned naming the invalid entry


@_SKIP
def test_rejects_unknown_target_action_in_scoped_after() -> None:
    """AC-1: a scoped `after` entry targeting an undeclared action produces an error."""
    # Given a config where after contains "@dependencies:nonexistent"
    # When check_actions runs
    # Then an error diagnostic is returned naming the invalid entry


@_SKIP
def test_scoped_self_reference_does_not_trigger_same_work_cycle() -> None:
    """AC-1: `@dependencies:deliver` on `deliver` is not a same-Work `after` cycle."""
    # Given a config where deliver has after = ["define", "@dependencies:deliver"]
    # When check_actions runs
    # Then no cycle diagnostic is produced while same-Work cycles still fail
