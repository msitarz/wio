# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `WIO_AUTO` in `wio next` (AC-1, AC-2)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.CLI)
@pytest.mark.skip(reason="pending implementation")
def test_wio_next_bypasses_human_gate_and_resurfaces_when_unset(wio: Wio) -> None:
    """AC-2: `wio next` advances under WIO_AUTO and resurfaces confirm when unset."""
    # Given a repository with a Work stopped at a judge = "human" gate
    del wio
    # When wio next runs with WIO_AUTO enabled and then unset
    # Then the human gate is bypassed while enabled and resurfaces once unset
