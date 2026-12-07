# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for action guidance in both forms of wio next."""

import pytest


@pytest.mark.skip(reason="Action guidance is wired in the next delivery stage.")
def test_ready_successor_shows_setup_and_both_handoffs() -> None:
    """A completed define handoff coexists with the delivery preview."""
    # Given completed define and a one-stage delivery with guidance
    # When both forms of next run in text and JSON modes
    # Then they show the prolog, the available define epilog, and the preview
