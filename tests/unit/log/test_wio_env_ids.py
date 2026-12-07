# SPDX-License-Identifier: Apache-2.0
"""Test stubs for unconditional `WIO_*` recording in `wio.log` (AC-5)."""

import pytest


@pytest.mark.skip(reason="pending implementation")
def test_identify_always_records_wio_prefixed_variables() -> None:
    """AC-5: all set WIO_* variables appear in SessionIdentity.ids in sorted order."""
    # Given empty log.record_env_vars and WIO_AUTO, WIO_HOME, and SECRET_TOKEN set
    # When identify resolves the session identity
    # Then WIO_AUTO and WIO_HOME are recorded in sorted order without SECRET_TOKEN
