# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for consolidated `wio check` (`rmx453`)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

pytestmark = pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_default_wio_check_passes_when_all_five_topics_are_valid(wio: Wio) -> None:
    """AC-1: `wio check` validates all five topics and exits 0 when clean."""
    # Given a valid repository with config, templates, contracts, rules, and lockfile
    wio.fixture("config/rich")

    # When `wio check` runs with no topic arguments
    result = wio.run(["check"])

    # Then it prints the pass banner and exits 0
    assert result.stdout == "All checks pass.\n"
    assert result.exit_code == 0


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_default_wio_check_collects_errors_across_multiple_topics(wio: Wio) -> None:
    """AC-1: errors in templates and rules are collected in `sort_diagnostics` order."""
    # Given a valid config alongside an invalid template and an invalid rule
    wio.fixture("config/rich")
    wio.put(".agents/wio/rules/docs/DOC001.md", b"bad rule\n")

    # When `wio check` runs with no topic arguments
    result = wio.run(["check"])

    # Then stdout reports findings across topics and exits 1
    assert result.exit_code == 1
    assert result.stdout != ""


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_topic_subset_and_deduplication_and_unknown_topic_rejection(wio: Wio) -> None:
    """AC-2: subset runs requested topics; duplicates dedup; unknown exits 2."""
    # Given a repository with broken templates, contracts, and rules
    wio.fixture("config/rich")

    # When subset, duplicate, and unknown topic invocations run
    subset = wio.run(["check", "contracts"])
    dedup = wio.run(["check", "rules", "rules"])
    unknown = wio.run(["check", "unknown"])

    # Then subset/dedup exit cleanly or 1 without duplicates and unknown exits 2
    assert subset.exit_code in {0, 1}
    assert dedup.exit_code in {0, 1}
    assert unknown.exit_code == 2
    assert unknown.stdout == ""
    assert "config" in unknown.stderr


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_invalid_config_stops_downstream_checks_with_exit_1(wio: Wio) -> None:
    """AC-3: invalid `.agents/wio/config.toml` emits diagnostics and exits 1."""
    # Given an invalid config alongside broken templates or contracts
    wio.fixture("config/invalid")

    # When `wio check` runs
    result = wio.run(["check"])

    # Then config diagnostics go to stdout, stderr stays empty, and exit is 1
    assert result.exit_code == 1
    assert result.stderr == ""
    assert "error:" in result.stdout


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
@pytest.mark.channels(Channel.CLI)
def test_outside_repository_or_missing_config_exits_2(wio: Wio) -> None:
    """AC-3: missing repository or `.agents/wio/config.toml` exits 2 on stderr."""
    # Given a directory outside any git repository

    # When `wio check` runs
    result = wio.run(["check"])

    # Then stdout is empty, stderr explains the error, and exit is 2
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr != ""


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_lockfile_absent_passes_and_drifted_fails_json(wio: Wio) -> None:
    """AC-4/AC-5: absent lockfile passes while drifted lockfile fails in JSON."""
    # Given a valid repository without `.agents/wio/wio.lock`
    wio.fixture("config/rich")

    # When `wio check --json` runs without a lockfile and then with a malformed one
    clean = wio.run(["check", "--json"])
    wio.put(".agents/wio/wio.lock", b"invalid = [toml\n")
    broken = wio.run(["check", "--json"])

    # Then clean prints `[]` and exits 0; malformed emits lockfile error and exits 1
    assert (json.loads(clean.stdout), clean.exit_code) == ([], 0)
    errors = json.loads(broken.stdout)
    assert broken.exit_code == 1
    assert any(
        item["severity"] == "error" and item["where"] == ".agents/wio/wio.lock"
        for item in errors
    )


@pytest.mark.skip(reason="Stubbed until wio check wiring and implementation")
def test_wio_describe_check_documents_command_in_text_and_json(wio: Wio) -> None:
    """AC-7: `wio describe check` succeeds in text and JSON."""
    # Given a clean installation

    # When `wio describe check` runs in text and JSON modes
    text = wio.run(["describe", "check"])
    as_json = wio.run(["describe", "check", "--json"])

    # Then both succeed and describe `wio check`
    assert text.exit_code == 0
    assert as_json.exit_code == 0
    assert json.loads(as_json.stdout)["name"] == "check"
