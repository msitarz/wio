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
    "name", ["config", "contracts", "templates", "rules", "trailers"]
)
def test_schema_references_are_offline_and_deterministic(wio: Wio, name: str) -> None:
    """Each schema command emits stable text and JSON without project config."""
    # Given an empty directory outside a repository
    # When the command is run twice in each format
    text = [wio.run(["describe", name]) for _ in range(2)]
    data = [wio.run(["describe", name, "--json"]) for _ in range(2)]
    # Then both formats succeed and have stable, newline-terminated output
    for runs in (text, data):
        assert runs[0].exit_code == 0
        assert runs[0] == runs[1]
        assert runs[0].stdout.endswith("\n")
        assert not runs[0].stdout.endswith("\n\n")
    assert len(data[0].stdout.splitlines()) == 1
    description = json.loads(data[0].stdout)
    assert description["name"] == name
    references = description["references"]
    assert references
    text_lines = set(text[0].lines)
    for table in references:
        assert table["entries"]
        expected_lines = {f"{table['title']}:"}
        expected_lines.update(
            f"  {entry['key']} ({entry['value']}): {entry['description']}"
            for entry in table["entries"]
        )
        assert expected_lines <= text_lines
