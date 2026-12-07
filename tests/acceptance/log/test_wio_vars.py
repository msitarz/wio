# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for unconditional `WIO_*` logging in `wio.log` (AC-5)."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox


@pytest.mark.channels(Channel.CLI)
def test_event_log_always_records_wio_variables(wio: Wio, sandbox: Sandbox) -> None:
    """AC-5: event envelopes record WIO_* variables regardless of record_env_vars."""
    # Given empty log.record_env_vars, WIO_AUTO="1", WIO_HOME, and SECRET_TOKEN
    wio.fixture("trailers/command")
    config = Path(".agents/wio/config.toml")
    current = wio.read(str(config)).decode("utf-8")
    wio.put(str(config), (current + "\n[log]\nrecord_env_vars = []\n").encode("utf-8"))
    wio.commit("feat: add work and empty record_env_vars")
    home = Path(sandbox.env["WIO_HOME"])
    home.mkdir()
    sandbox.env.update(WIO_AUTO="1", SECRET_TOKEN="hunter2")

    # When a review is recorded and then WIO_LOG="off" disables recording
    recorded = wio.run(
        ["trailers", "k3m9xq", "deliver", "architecture-review", "--result", "pass"]
    )
    (events_file,) = (home / "log").glob("*/events.jsonl")
    before_off = events_file.read_bytes().splitlines()
    sandbox.env["WIO_LOG"] = "off"
    silent = wio.run(
        ["trailers", "k3m9xq", "deliver", "architecture-review", "--result", "pass"]
    )
    after_off = events_file.read_bytes().splitlines()

    # Then WIO_AUTO and WIO_HOME are recorded in sorted order without SECRET_TOKEN,
    # and WIO_LOG="off" still writes no additional event
    assert (recorded.exit_code, recorded.stderr) == (0, "")
    assert (silent.exit_code, silent.stderr) == (0, "")
    assert len(before_off) == 1
    assert len(after_off) == 1
    ids = json.loads(before_off[0])["ids"]
    assert list(ids.items()) == [
        ("WIO_AUTO", "1"),
        ("WIO_HOME", str(home)),
    ]
    assert "SECRET_TOKEN" not in ids
