# SPDX-License-Identifier: Apache-2.0
"""Test stubs for `WIO_AUTO` human-gate bypass in `wio.next` (AC-1, AC-2)."""

import pytest


@pytest.mark.skip(reason="pending implementation")
def test_evaluate_next_bypasses_unconfirmed_human_gate_when_auto() -> None:
    """AC-2: unconfirmed human gates advance under auto=True and stay gated off."""
    # Given a Work whose next pending stage is an unconfirmed human gate
    # When evaluate_next runs with auto=True and then auto=False
    # Then auto=True advances past the gate and auto=False surfaces confirm


@pytest.mark.skip(reason="pending implementation")
def test_evaluate_next_preserves_non_pass_human_and_agent_gates() -> None:
    """AC-2: explicit non-pass human records and agent gates remain enforced."""
    # Given a non-pass human gate record and an unconfirmed agent gate
    # When evaluate_next runs with auto=True
    # Then neither gate is bypassed


@pytest.mark.skip(reason="pending implementation")
def test_next_command_validates_wio_auto_from_environment() -> None:
    """AC-1 and AC-2: NextCommand validates WIO_AUTO even before any human gate."""
    # Given a NextCommand wired with an Environment holding an invalid WIO_AUTO
    # When NextCommand runs
    # Then WioError is raised
