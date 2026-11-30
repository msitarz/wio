# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio next [<work>] [--json]`."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_ACTIVE_WORK = b"""\
<!-- wio
id = "aaa111"
roots = []
depends_on = []

[actions]
define = ["define"]
-->

# Sample Work
"""


@pytest.mark.channels(Channel.CLI)
def test_next_lists_ready_works_or_reports_none(wio: Wio) -> None:
    """AC-1: `wio next` and `--json` report ready Works or none and exit 0."""
    # Given a git repository with valid config and no Works yet
    wio.fixture("config/rich")
    wio.commit("init")

    # When `wio next` and `wio next --json` run with no Works
    empty_text = wio.run(["next"])
    empty_json = wio.run(["next", "--json"])

    # Then both exit 0 and report no ready Works
    assert empty_text.exit_code == 0
    assert "no" in empty_text.stdout.lower()
    assert empty_json.exit_code == 0
    assert json.loads(empty_json.stdout) == []


@pytest.mark.channels(Channel.CLI)
def test_next_active_work_is_read_only_and_deterministic(wio: Wio) -> None:
    """AC-1, AC-2, C-1, C-3: active Work advice is read-only and deterministic."""
    # Given a git repository with one active Work contract committed
    wio.fixture("config/rich")
    wio.put(".agents/wio/works/sample/README.md", _ACTIVE_WORK)
    wio.commit("init")
    before = wio.fingerprint(".")

    # When `wio next` and `wio next aaa111` run twice in text and JSON modes
    list_text_1 = wio.run(["next"])
    list_text_2 = wio.run(["next"])
    list_json_1 = wio.run(["next", "--json"])
    list_json_2 = wio.run(["next", "--json"])
    one_json = wio.run(["next", "aaa111", "--json"])
    after = wio.fingerprint(".")

    # Then outputs are byte-for-byte deterministic, include the active Work,
    # and leave the repository completely untouched
    assert list_text_1.exit_code == 0
    assert list_text_1.stdout == list_text_2.stdout
    assert "wio context aaa111 define define" in list_text_1.stdout
    assert list_json_1.exit_code == 0
    assert list_json_1.stdout == list_json_2.stdout
    items = json.loads(list_json_1.stdout)
    assert len(items) == 1
    assert items[0]["work_id"] == "aaa111"
    assert items[0]["command"] == "wio context aaa111 define define"
    assert "wio next aaa111" in items[0]["follow_up"]
    assert one_json.exit_code == 0
    assert json.loads(one_json.stdout) == items[0]
    assert after == before


@pytest.mark.channels(Channel.CLI)
def test_next_unknown_work_exits_2(wio: Wio) -> None:
    """AC-2: `wio next <unknown>` prints an error to stderr and exits 2."""
    # Given a git repository with valid config and no Works
    wio.fixture("config/rich")
    wio.commit("init")

    # When `wio next nosuch` runs
    result = wio.run(["next", "nosuch"])

    # Then it exits 2 and names the unknown Work on stderr
    assert result.exit_code == 2
    assert "nosuch" in result.stderr


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_next_is_discoverable_via_help_and_describe(wio: Wio) -> None:
    """AC-3: `wio next --help`, `wio describe`, and `wio describe next` include next."""
    # Given no repository or config is needed

    # When `wio next --help`, `wio describe`, and `wio describe next` run
    help_run = wio.run(["next", "--help"])
    overview = wio.run(["describe"])
    detail = wio.run(["describe", "next"])

    # Then all exit 0 and describe `next`
    assert help_run.exit_code == 0
    assert "--json" in help_run.stdout
    assert overview.exit_code == 0
    assert "next" in overview.stdout
    assert detail.exit_code == 0
    assert "wio next [<work>] [--json]" in detail.stdout
