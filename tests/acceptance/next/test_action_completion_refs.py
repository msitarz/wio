# SPDX-License-Identifier: Apache-2.0
"""End-to-end CLI acceptance tests for parent Work `wvh73d` (action completion refs)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_CONFIG = b"""\
[works]
hierarchy = "nesting"

[trailers]
reader = "scan"

[actions.define]
description = "Define"
completion_ref = "refs/remotes/origin/main"

[actions.deliver]
description = "Deliver"
after = ["define", "@dependencies:deliver", "@descendants:deliver"]
invalidated_by = ["define", "@descendants:deliver"]

[stages.define]
goal = "Define contract"

[stages.review-contract]
gate = true
judge = "human"

[stages.architecture]
goal = "Write boundaries"

[works.defaults.actions]
define = ["define", "review-contract"]
deliver = ["architecture"]
"""

_WORK_CONTRACT = b"""\
<!-- wio
id = "aaa111"
roots = []
depends_on = []
-->

# Sample Work
"""

_DEFINE_RECORDS = (
    "Wio-Work: aaa111\nWio-Action: define\nWio-Stage: define\n\n"
    "Wio-Work: aaa111\nWio-Action: define\nWio-Stage: review-contract\n"
    "Wio-Result: pass\nWio-Judge: human"
)


_EXPECTED_AWAITING_BLOCKER = [
    {
        "work_id": "aaa111",
        "action": "define",
        "ref": "refs/remotes/origin/main",
        "reason": "awaiting_ref",
    }
]


def _init_repo(wio: Wio) -> str:
    """Initialize a git repo on `main` with `refs/remotes/origin/main`."""
    wio.driver.git(["init", "-b", "main"])
    wio.driver.git(["config", "user.name", "Test"])
    wio.driver.git(["config", "user.email", "test@example.com"])
    wio.put(".agents/wio/config.toml", _CONFIG)
    wio.commit("chore: init config")
    base_sha = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()
    wio.driver.git(["update-ref", "refs/remotes/origin/main", base_sha])
    return base_sha


def _repo_snapshot(wio: Wio) -> tuple[str, str, dict[str, str]]:
    """Capture refs, git index, and worktree file hashes to assert read-only runs."""
    refs = wio.driver.git(["show-ref"]).stdout
    index = wio.driver.git(["ls-files", "--stage"]).stdout
    worktree = wio.fingerprint(".")
    return (refs, index, worktree)


@pytest.mark.channels(Channel.CLI)
def test_define_handoff_before_and_after_squash_merge(wio: Wio) -> None:
    """AC-1: pending before squash merge, ready from a checkout based on origin/main."""
    # Given a locally approved definition on a feature branch before squash merge
    base_sha = _init_repo(wio)
    wio.driver.git(["checkout", "-b", "feat/define-aaa111"])
    wio.put(".agents/wio/works/sample/README.md", _WORK_CONTRACT)
    wio.commit(f"docs: define aaa111\n\n{_DEFINE_RECORDS}")
    before_run = _repo_snapshot(wio)

    # When `wio next aaa111` and `wio next` run before the squash merge
    blocked_one = wio.run(["next", "aaa111", "--json"])
    blocked_all = wio.run(["next", "--json"])
    blocked_text = wio.run(["next", "aaa111"])
    after_blocked_run = _repo_snapshot(wio)

    # Then both report define awaiting refs/remotes/origin/main and leave repo untouched
    assert blocked_one.exit_code == 0
    assert blocked_all.exit_code == 0
    assert blocked_text.exit_code == 0
    one_data = json.loads(blocked_one.stdout)
    all_data = json.loads(blocked_all.stdout)
    assert one_data["status"] == "blocked"
    assert one_data["command"] is None
    assert one_data["completion_blockers"] == _EXPECTED_AWAITING_BLOCKER
    assert all_data == [one_data]
    assert "define" in blocked_text.stdout
    assert "refs/remotes/origin/main" in blocked_text.stdout
    assert after_blocked_run == before_run

    # When origin/main receives a squash commit with the definition records
    # and a delivery checkout is based on origin/main
    wio.driver.git(["checkout", "-b", "deliver/aaa111", base_sha])
    wio.put(".agents/wio/works/sample/README.md", _WORK_CONTRACT)
    wio.commit(f"docs: squash define aaa111 (#1)\n\n{_DEFINE_RECORDS}")
    squash_sha = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()
    wio.driver.git(["update-ref", "refs/remotes/origin/main", squash_sha])
    before_ready = _repo_snapshot(wio)
    ready_one = wio.run(["next", "aaa111", "--json"])
    after_ready = _repo_snapshot(wio)

    # Then delivery is proposed and repo state remains untouched
    assert ready_one.exit_code == 0
    ready_data = json.loads(ready_one.stdout)
    assert ready_data["status"] == "ready"
    assert ready_data["action"] == "deliver"
    assert ready_data["stage"] == "architecture"
    assert ready_data["command"] == "wio context aaa111 deliver architecture"
    assert "completion_blockers" not in ready_data
    assert after_ready == before_ready


@pytest.mark.channels(Channel.CLI)
def test_newer_local_definition_waits_for_its_own_landing(wio: Wio) -> None:
    """AC-1: a newer local definition stays blocked even with identical trailers."""
    # Given an approved definition landed on origin/main and a newer local definition
    _init_repo(wio)
    wio.put(".agents/wio/works/sample/README.md", _WORK_CONTRACT)
    wio.commit(f"docs: define aaa111\n\n{_DEFINE_RECORDS}")
    landed_sha = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()
    wio.driver.git(["update-ref", "refs/remotes/origin/main", landed_sha])
    wio.driver.git(["checkout", "-b", "feat/redefine-aaa111"])
    wio.commit(f"docs: redefine aaa111\n\n{_DEFINE_RECORDS}", empty=True)
    before = _repo_snapshot(wio)

    # When `wio next aaa111 --json` runs on the feature branch
    result = wio.run(["next", "aaa111", "--json"])
    after = _repo_snapshot(wio)

    # Then delivery stays blocked on the newer unlanded run
    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert data["status"] == "blocked"
    assert data["command"] is None
    assert data["completion_blockers"] == _EXPECTED_AWAITING_BLOCKER
    assert after == before


@pytest.mark.channels(Channel.CLI)
def test_unfetched_completion_ref_reports_ref_unavailable(wio: Wio) -> None:
    """An absent remote-tracking ref reports `ref_unavailable` end-to-end."""
    # Given a locally approved definition and no refs/remotes/origin/main in the repo
    _init_repo(wio)
    wio.driver.git(["update-ref", "-d", "refs/remotes/origin/main"])
    wio.put(".agents/wio/works/sample/README.md", _WORK_CONTRACT)
    wio.commit(f"docs: define aaa111\n\n{_DEFINE_RECORDS}")

    # When `wio next aaa111` runs in JSON and text modes
    as_json = wio.run(["next", "aaa111", "--json"])
    as_text = wio.run(["next", "aaa111"])

    # Then JSON reports ref_unavailable and text advises fetching the ref
    assert as_json.exit_code == 0
    data = json.loads(as_json.stdout)
    assert data["status"] == "blocked"
    assert data["completion_blockers"][0]["reason"] == "ref_unavailable"
    assert "refs/remotes/origin/main" in as_text.stdout
    assert "fetch" in as_text.stdout


@pytest.mark.channels(Channel.CLI)
def test_available_epilog_coexists_with_pending_completion_ref(wio: Wio) -> None:
    """AC-2: available define epilog and pending completion ref appear together."""
    # Given define has an epilog and completion_ref, and its approved run has not landed
    _init_repo(wio)
    config_with_epilog = _CONFIG.replace(
        b'completion_ref = "refs/remotes/origin/main"\n',
        b'completion_ref = "refs/remotes/origin/main"\n'
        b'epilog = "Open or update the contract PR."\n',
    )
    wio.put(".agents/wio/config.toml", config_with_epilog)
    wio.put(".agents/wio/works/sample/README.md", _WORK_CONTRACT)
    wio.commit(f"docs: define aaa111\n\n{_DEFINE_RECORDS}")

    # When both aggregate and targeted `wio next` run in JSON and text modes
    agg_json = wio.run(["next", "--json"])
    tgt_json = wio.run(["next", "aaa111", "--json"])
    agg_text = wio.run(["next"])
    tgt_text = wio.run(["next", "aaa111"])

    # Then both show the available epilog and pending completion ref with no command
    assert agg_json.exit_code == 0
    assert tgt_json.exit_code == 0
    assert agg_text.exit_code == 0
    assert tgt_text.exit_code == 0
    tgt_data = json.loads(tgt_json.stdout)
    assert json.loads(agg_json.stdout) == [tgt_data]
    assert tgt_data["status"] == "blocked"
    assert tgt_data["command"] is None
    assert "prolog" not in tgt_data
    assert tgt_data["completion_blockers"] == _EXPECTED_AWAITING_BLOCKER
    assert tgt_data["epilogs"] == [
        {
            "action": "define",
            "instruction": "Open or update the contract PR.",
            "available": True,
        }
    ]
    for text in (agg_text.stdout, tgt_text.stdout):
        assert "Open or update the contract PR." in text
        assert "refs/remotes/origin/main" in text
        assert "wio context" not in text
