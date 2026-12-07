# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `WIO_*` logging in `wio.log` (AC-5)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.CLI)
@pytest.mark.skip(reason="pending implementation")
def test_event_log_always_records_wio_variables(wio: Wio) -> None:
    """AC-5: event envelopes record WIO_* variables regardless of record_env_vars."""
    # Given WIO_AUTO and an unrelated secret variable in the environment
    del wio
    # When a log event is recorded with empty log.record_env_vars
    # Then the serialized envelope records WIO_AUTO and omits the secret
