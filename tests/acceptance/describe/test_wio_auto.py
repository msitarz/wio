# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio describe` `WIO_AUTO` docs (AC-4)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_reports_wio_auto_invariants(wio: Wio) -> None:
    """AC-4: `wio describe` reports WIO_AUTO and WIO_* invariants offline."""
    # Given no repository state

    # When wio describe next, context, and log run in text and JSON
    next_text = wio.run(["describe", "next"])
    next_json = wio.run(["describe", "next", "--json"])
    ctx_text = wio.run(["describe", "context"])
    ctx_json = wio.run(["describe", "context", "--json"])
    log_text = wio.run(["describe", "log"])
    log_json = wio.run(["describe", "log", "--json"])

    # Then all exit 0 and document WIO_AUTO bypass, guidance, and WIO_* recording
    for result in (next_text, next_json, ctx_text, ctx_json, log_text, log_json):
        assert result.exit_code == 0

    assert "WIO_AUTO" in next_text.stdout
    next_invariants = " ".join(json.loads(next_json.stdout)["invariants"])
    assert "WIO_AUTO" in next_invariants
    assert "agent-judged" in next_invariants

    assert "WIO_AUTO" in ctx_text.stdout
    ctx_invariants = " ".join(json.loads(ctx_json.stdout)["invariants"])
    assert "WIO_AUTO" in ctx_invariants

    assert "WIO_*" in log_text.stdout
    log_invariants = " ".join(json.loads(log_json.stdout)["invariants"])
    assert "WIO_*" in log_invariants
    assert "log.record_env_vars" in log_invariants
