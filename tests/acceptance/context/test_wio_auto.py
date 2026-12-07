# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `WIO_AUTO` in `wio context` (AC-1, AC-3)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.skip(reason="pending implementation")
def test_wio_context_human_gate_reflects_wio_auto(wio: Wio) -> None:
    """AC-3: `wio context` reports active WIO_AUTO bypass on a human gate."""
    # Given a repository with a judge = "human" stage and WIO_AUTO enabled
    del wio
    # When wio context runs for that stage
    # Then the compiled guidance notes WIO_AUTO bypass without --judge human
