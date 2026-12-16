# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for `wio next` harness-aware stage overrides (AC-4)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_CONFIG = ".agents/wio/config.toml"
_WORK = b"""\
<!-- wio
id = "aaa111"
roots = []
depends_on = []

[actions]
deliver = ["review"]
-->

# Sample Work
"""


_CONFIG_BODY = b"""\
[works.defaults.actions]
deliver = ["review"]

[actions.deliver]
description = "Deliver."

[stages.review]
goal = "Review."
session = "any"
next_metadata = "default"

[stages.review.harnesses.codex]
session = "fresh"
next_metadata = "model=luna"
"""


@pytest.mark.channels(Channel.CLI)
def test_next_emits_resolved_session_and_next_metadata_for_active_harness(
    wio: Wio, sandbox: Sandbox
) -> None:
    """AC-4: `wio next` text and JSON reflect active-harness overrides."""
    # Given a committed Work whose stage configures per-harness session and metadata
    wio.fixture("config/rich")
    wio.put(_CONFIG, _CONFIG_BODY)
    wio.put(".agents/wio/works/sample/README.md", _WORK)
    wio.commit("init")
    sandbox.env["CODEX_THREAD_ID"] = "thread-1"

    # When `wio next` runs in text and JSON modes
    text_out = wio.run(["next"])
    json_out = wio.run(["next", "--json"])

    # Then both reflect resolved session = "fresh" and next_metadata without harness
    assert text_out.exit_code == 0
    assert "session: fresh" in text_out.stdout
    assert "next metadata: model=luna" in text_out.stdout
    assert json_out.exit_code == 0
    (item,) = json.loads(json_out.stdout)
    assert item["session"] == "fresh"
    assert item["next_metadata"] == "model=luna"
    assert "harness" not in item
