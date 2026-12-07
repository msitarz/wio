# SPDX-License-Identifier: Apache-2.0
"""Test stubs for `wio.env.auto_mode` (AC-1)."""

import pytest


@pytest.mark.skip(reason="pending implementation")
def test_auto_mode_classifies_disabled_values() -> None:
    """AC-1: unset, empty, whitespace, 0, false, no, and off return False."""
    # Given an environment with WIO_AUTO unset or set to a disabled value
    # When auto_mode evaluates the environment
    # Then it returns False


@pytest.mark.skip(reason="pending implementation")
def test_auto_mode_classifies_enabled_values() -> None:
    """AC-1: 1, true, yes, and on (with whitespace/case variants) return True."""
    # Given an environment with WIO_AUTO set to an enabled value
    # When auto_mode evaluates the environment
    # Then it returns True


@pytest.mark.skip(reason="pending implementation")
def test_auto_mode_rejects_invalid_values() -> None:
    """AC-1: invalid WIO_AUTO values raise WioError naming WIO_AUTO and values."""
    # Given an environment with WIO_AUTO set to an invalid value
    # When auto_mode evaluates the environment
    # Then WioError is raised naming WIO_AUTO and the accepted values
