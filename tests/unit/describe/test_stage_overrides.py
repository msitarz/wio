# SPDX-License-Identifier: Apache-2.0
"""Test stubs for `wio describe` Stage schema and resolution parity (AC-6)."""

import pytest

from wio.describe import (
    describe_command,
    render_command_json,
    render_command_text,
)


@pytest.mark.skip(
    reason="Pending promote-describe updates for Stage overrides (xk2n8n)."
)
def test_describe_config_and_next_document_stage_overrides_without_continuable() -> (
    None
):
    """AC-6 stub: `wio describe config` and `next` cover new Stage schema."""
    # Given the config and next command descriptors
    cfg = describe_command("config")
    nxt = describe_command("next")

    # When rendered in text and JSON
    forms = (
        render_command_text(cfg),
        render_command_json(cfg),
        render_command_text(nxt),
        render_command_json(nxt),
    )

    # Then continuable is gone and next_metadata + harness overrides are documented
    assert all("continuable" not in form for form in forms)
    assert all("do not continue it" not in form for form in forms)
    assert "next_metadata" in forms[0]
    assert "stages.<name>.harnesses.<name>" in forms[0]
    assert "next_metadata" in forms[2]
