# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for workflow overview and command semantics."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_overview_concepts_reflect_configured_actions_and_stages(
    wio: Wio,
) -> None:
    """The overview defines configured actions and gate constraints in both formats."""
    # Given no repository or config is needed
    # When describing the engine as text and JSON
    plain = wio.run(["describe"])
    structured = wio.run(["describe", "--json"])
    # Then both outputs explain actions and human gates
    assert plain.exit_code == structured.exit_code == 0
    data = json.loads(structured.stdout)
    concepts = {item["name"]: item["summary"] for item in data["concepts"]}
    assert "no actions are built in" in concepts["Action"]
    assert 'judge = "human"' in concepts["Stage"]
    assert concepts["Action"] in plain.stdout
    assert concepts["Stage"] in plain.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_overview_exposes_workflow_in_text_and_json(wio: Wio) -> None:
    """The workflow overview appears with the same content in both formats."""
    # Given no repository or config is needed
    # When describing the engine as text and JSON
    plain = wio.run(["describe"])
    structured = wio.run(["describe", "--json"])
    # Then the four workflow sections appear in each output
    assert plain.exit_code == structured.exit_code == 0
    assert "Workflow:" in plain.stdout
    data = json.loads(structured.stdout)
    assert {
        "version",
        "summary",
        "exit_codes",
        "concepts",
        "commands",
        "workflow",
    } <= data.keys()
    assert [step["name"] for step in data["workflow"]] == [
        "Bootstrap",
        "Runtime loop",
        "State boundaries",
        "Gates and reviews",
    ]
    for step in data["workflow"]:
        assert step["summary"] in plain.stdout
    assert structured.stdout.endswith("\n")
    assert structured.stdout.count("\n") == 1


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_workflow_commands_expose_behavioral_invariants(wio: Wio) -> None:
    """Each workflow command exposes its invariants in text and JSON."""
    # Given the commands and representative behavioral distinctions
    expected = {
        "init": "[works.defaults.actions]",
        "next": "on_demand",
        "context": "non-blockingly",
        "log": "git history",
        "trailers": "--result",
        "lock": "exits 1",
    }
    # When each command is described in both formats
    for name, term in expected.items():
        plain = wio.run(["describe", name])
        structured = wio.run(["describe", name, "--json"])
        # Then its relevant invariant is visible in both outputs
        assert plain.exit_code == structured.exit_code == 0
        assert term in plain.stdout
        assert term in " ".join(json.loads(structured.stdout)["invariants"])
