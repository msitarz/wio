# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for consolidated `wio check` (`rmx453`)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

pytestmark = pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)

_CONFIG = b"""\
[works.defaults.actions]
deliver = ["implement"]

[actions.deliver]
description = "Deliver"

[roots.docs]
paths = ["."]
rule_presets = ["docs.all"]

[rulesets.docs]

[stages.implement]
goal = "Implement."
"""

_TEMPLATE = b"# Feature\n"

_WORK = b"""\
<!-- wio
id = "k3m9xq"
roots = ["docs"]
-->

# Demo
"""

_RULESET = b'[families]\nDOC = "Docs"\n'

_RULE = b"""\
<!-- wio
code = "DOC001"
name = "keep-clear"
-->

Keep docs clear.
"""


_BAD_TEMPLATE = b'<!-- wio\nkind = "feature"\ntickets = "x"\n-->\n\n# Bad\n'
_BAD_CONTRACT = b'<!-- wio\nid = "brk001"\ntemplate = "nosuch"\n-->\n\n# Broken\n'
_BAD_RULE = b'<!-- wio\ncode = "XYZ999"\nname = "bad"\n-->\n\nBad rule.\n'


def _write_valid_project(wio: Wio) -> None:
    """Populate `wio` with a minimal valid config, template, Work, and rule."""
    wio.fixture("rules/base")
    wio.put(".agents/wio/config.toml", _CONFIG)
    wio.put(".agents/wio/templates/feature.leaf.md", _TEMPLATE)
    wio.put(".agents/wio/works/demo/README.md", _WORK)
    wio.put(".agents/wio/rules/docs/ruleset.toml", _RULESET)
    wio.put(".agents/wio/rules/docs/DOC001-keep-clear.md", _RULE)


def test_default_wio_check_passes_when_all_five_topics_are_valid(wio: Wio) -> None:
    """AC-1/A-1: `wio check` validates all five topics from root or subdir."""
    # Given a valid repository with config, templates, contracts, rules, and lockfile
    _write_valid_project(wio)
    wio.put("sub/keep.txt", b"")
    assert wio.run(["lock"]).exit_code == 0

    # When `wio check` runs from the repository root and from a subdirectory
    result = wio.run(["check"])
    from_sub = wio.run(["check"], directory="sub")

    # Then both print the pass banner and exit 0
    assert (result.stdout, result.exit_code) == ("All checks pass.\n", 0)
    assert (from_sub.stdout, from_sub.exit_code) == ("All checks pass.\n", 0)


def test_default_wio_check_collects_errors_across_multiple_topics(wio: Wio) -> None:
    """AC-1: errors in templates and rules are collected in `sort_diagnostics` order."""
    # Given a valid config alongside an invalid template and an invalid rule
    _write_valid_project(wio)
    wio.put(".agents/wio/templates/bad.md", _BAD_TEMPLATE)
    wio.put(".agents/wio/rules/docs/DOC002-bad.md", _BAD_RULE)

    # When `wio check` runs with no topic arguments
    result = wio.run(["check"])

    # Then stdout reports findings across both topics in sort_diagnostics order, exit 1
    assert result.exit_code == 1
    rule_idx = result.stdout.index(".agents/wio/rules/docs/DOC002-bad.md")
    tmpl_idx = result.stdout.index(".agents/wio/templates/bad.md")
    assert rule_idx < tmpl_idx


def test_topic_subset_and_deduplication_and_unknown_topic_rejection(wio: Wio) -> None:
    """AC-2: subset runs requested topics; duplicates dedup; unknown exits 2."""
    # Given a repository with broken templates, contracts, and rules
    _write_valid_project(wio)
    wio.put(".agents/wio/templates/bad.md", _BAD_TEMPLATE)
    wio.put(".agents/wio/works/broken/README.md", _BAD_CONTRACT)
    wio.put(".agents/wio/rules/docs/DOC002-bad.md", _BAD_RULE)

    # When subset, duplicate, and unknown topic invocations run
    subset = wio.run(["check", "contracts"])
    dedup = wio.run(["check", "rules", "rules"])
    unknown = wio.run(["check", "unknown"])

    # Then subset isolates contracts, dedup runs rules once, and unknown exits 2
    assert subset.exit_code == 1
    assert ".agents/wio/works/broken/README.md" in subset.stdout
    assert ".agents/wio/templates/bad.md" not in subset.stdout
    assert ".agents/wio/rules/docs/DOC002-bad.md" not in subset.stdout
    assert dedup.exit_code == 1
    rule_lines = [line for line in dedup.stdout.splitlines() if "DOC002-bad.md" in line]
    assert len(rule_lines) == 1
    assert unknown.exit_code == 2
    assert unknown.stdout == ""
    for topic in ("config", "templates", "contracts", "rules", "lock"):
        assert topic in unknown.stderr


def test_invalid_config_stops_downstream_checks_with_exit_1(wio: Wio) -> None:
    """AC-3: invalid `.agents/wio/config.toml` emits diagnostics and exits 1."""
    # Given an invalid config alongside broken templates and contracts
    wio.fixture("config/invalid")
    wio.put(".agents/wio/templates/bad.md", _BAD_TEMPLATE)
    wio.put(".agents/wio/works/broken/README.md", _BAD_CONTRACT)

    # When `wio check` runs
    result = wio.run(["check"])
    as_json = wio.run(["check", "templates", "--json"])

    # Then config diagnostics go to stdout, downstream skips, stderr empty, exit 1
    assert result.exit_code == 1
    assert result.stderr == ""
    assert "works.nonsense" in result.stdout
    assert ".agents/wio/templates/bad.md" not in result.stdout
    assert ".agents/wio/works/broken/README.md" not in result.stdout
    assert as_json.exit_code == 1
    assert as_json.stderr == ""
    payload = json.loads(as_json.stdout)
    assert len(payload) == 1
    assert payload[0]["where"] == "works.nonsense"


@pytest.mark.channels(Channel.CLI)
def test_outside_repository_or_missing_config_exits_2(wio: Wio) -> None:
    """AC-3: missing repository or `.agents/wio/config.toml` exits 2 on stderr."""
    # Given a directory outside any git repository

    # When `wio check` runs with and without `--json`
    text = wio.run(["check"])
    as_json = wio.run(["check", "--json"])

    # Then stdout is empty, stderr explains the error, and exit is 2
    for result in (text, as_json):
        assert result.exit_code == 2
        assert result.stdout == ""
        assert result.stderr != ""


def test_lockfile_absent_passes_and_drifted_fails_json(wio: Wio) -> None:
    """AC-4/AC-5: absent lockfile passes while drifted/malformed fails in JSON."""
    # Given a valid repository without `.agents/wio/wio.lock`
    _write_valid_project(wio)

    # When `wio check --json` runs absent, then synced + drifted, then malformed
    clean = wio.run(["check", "--json"])
    assert wio.run(["lock"]).exit_code == 0
    wio.put(".agents/wio/templates/feature.leaf.md", b"# Feature v2\n")
    drifted = wio.run(["check", "--json"])
    wio.put(".agents/wio/wio.lock", b"invalid = [toml\n")
    broken = wio.run(["check", "--json"])

    # Then clean prints `[]` and exits 0; drifted and malformed emit lockfile errors
    assert (json.loads(clean.stdout), clean.exit_code) == ([], 0)
    for failed in (drifted, broken):
        errors = json.loads(failed.stdout)
        assert failed.exit_code == 1
        assert any(
            item["severity"] == "error" and item["where"] == ".agents/wio/wio.lock"
            for item in errors
        )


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
