# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for schema reference output outside a repository."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("config", "WIO_AUTO"),
        ("contracts", "nesting"),
        ("templates", "Template directives"),
        ("rules", "ruleset.toml"),
        ("trailers", "Wio-Work"),
    ],
)
def test_schema_references_are_offline_and_deterministic(
    wio: Wio, name: str, expected: str
) -> None:
    """Each schema command emits stable text and JSON without project config."""
    # Given an empty directory outside a repository
    # When the command is run twice in each format
    text = [wio.run(["describe", name]) for _ in range(2)]
    data = [wio.run(["describe", name, "--json"]) for _ in range(2)]
    # Then both formats succeed and have stable, newline-terminated output
    for runs in (text, data):
        assert all(run.exit_code == 0 for run in runs)
        assert runs[0].stdout == runs[1].stdout
        assert runs[0].stdout.endswith("\n")
        assert not runs[0].stdout.endswith("\n\n")
        assert expected in runs[0].stdout
    assert len(data[0].stdout.splitlines()) == 1
    assert json.loads(data[0].stdout)["name"] == name
