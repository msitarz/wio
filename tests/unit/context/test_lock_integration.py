# SPDX-License-Identifier: Apache-2.0
"""Unit tests for lockfile drift warnings and `lock_id` recording in `wio context`."""

import pytest

_SKIP = pytest.mark.skip(reason="architecture stub: pending implementation")


@_SKIP
def test_context_silent_when_lockfile_absent_or_up_to_date() -> None:
    """AC-1: no lockfile warning is emitted when lockfile is absent or matches tree."""
    # Given a ContextCommand with a LockChecker returning no warnings
    # When ContextCommand.run executes
    # Then exit code is 0 and no lockfile warning is written to stderr


@_SKIP
def test_context_warns_without_blocking_on_drift_or_malformed_lockfile() -> None:
    """AC-1: drift or malformed lockfile emits a warning and still returns 0."""
    # Given a ContextCommand with a LockChecker returning drift/malformed warnings
    # When ContextCommand.run executes
    # Then each warning is written to stderr and bundle compiles with exit code 0


@_SKIP
def test_context_event_records_lock_id_when_present_and_omits_when_absent() -> None:
    """AC-2: `context` event includes `lock_id` when valid and omits it when absent."""
    # Given a ContextEvent with lock_id set and another with lock_id=None
    # When encoded and decoded via event_lines
    # Then lock_id is preserved when present and omitted from JSON when None
