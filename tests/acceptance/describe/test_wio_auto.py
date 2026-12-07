# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `wio describe` `WIO_AUTO` docs (AC-4)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.skip(reason="pending implementation")
def test_describe_reports_wio_auto_invariants(wio: Wio) -> None:
    """AC-4: `wio describe` reports WIO_AUTO and WIO_* invariants offline."""
    # Given no repository state
    del wio
    # When wio describe next, context, and log run in text and JSON
    # Then all three document WIO_AUTO or unconditional WIO_* recording
