# SPDX-License-Identifier: Apache-2.0
"""System-level acceptance tests for parent Work `45f1sa` (`wio next`)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_CONFIG = b"""\
[works]
hierarchy = "nesting"

[actions.define]
description = "Define"

[actions.deliver]
description = "Deliver"
after = ["define"]
invalidated_by = ["define", "amend", "@descendants:deliver"]

[actions.amend]
description = "Amend"
on_demand = true

[stages.define]
goal = "Define contract"

[stages.review-contract]
goal = "Review contract"
gate = true
judge = "human"
session = "fresh"

[stages.architecture]
goal = "Write boundaries"

[stages.architecture-review]
goal = "Review boundaries"
gate = true
session = "fresh"

[stages.amend]
goal = "Amend contract"

[stages.review-amendment]
goal = "Review amendment"
gate = true
judge = "human"
session = "fresh"

[works.defaults.actions]
define = ["define", "review-contract"]
deliver = ["architecture", "architecture-review"]
amend = ["amend", "review-amendment"]
"""


def _contract(
    work_id: str,
    title: str,
    *,
    depends_on: tuple[str, ...] = (),
) -> bytes:
    """Build a minimal Work contract file."""
    deps = ", ".join(f'"{d}"' for d in depends_on)
    return (
        f'<!-- wio\nid = "{work_id}"\nroots = []\ndepends_on = [{deps}]\n-->\n\n'
        f"# {title}\n"
    ).encode()


def _init_repo(wio: Wio) -> None:
    """Initialize a git repo in the sandbox with `_CONFIG`."""
    wio.driver.git(["init"])
    wio.driver.git(["config", "user.name", "Test"])
    wio.driver.git(["config", "user.email", "test@example.com"])
    wio.put(".agents/wio/config.toml", _CONFIG)


@pytest.mark.channels(Channel.CLI)
def test_parallel_ready_blocking_and_done_lifecycle(wio: Wio) -> None:
    """AC-1 & AC-3: parallel ready Works, blocking on deps/children, and done."""
    # Given a parent Work with two parallel children and a dependent Work
    _init_repo(wio)
    wio.put(".agents/wio/works/par/README.md", _contract("par001", "Parent"))
    wio.put(".agents/wio/works/par/c1/README.md", _contract("chi001", "Child 1"))
    wio.put(".agents/wio/works/par/c2/README.md", _contract("chi002", "Child 2"))
    wio.put(
        ".agents/wio/works/dep/README.md",
        _contract("dep001", "Dependent", depends_on=("chi001",)),
    )
    wio.commit(
        "docs: define all\n\n"
        "Wio-Work: par001, chi001, chi002, dep001\n"
        "Wio-Action: define\nWio-Stage: define\n\n"
        "Wio-Work: par001, chi001, chi002, dep001\n"
        "Wio-Action: define\nWio-Stage: review-contract\n"
        "Wio-Result: pass\nWio-Judge: human"
    )

    # When `wio next --json` and `wio next par001 --json` run
    ready_items = json.loads(wio.run(["next", "--json"]).stdout)
    par_blocked = json.loads(wio.run(["next", "par001", "--json"]).stdout)
    dep_blocked = json.loads(wio.run(["next", "dep001", "--json"]).stdout)

    # Then both parallel children are ready, parent/dep are blocked
    assert [i["work_id"] for i in ready_items] == ["chi001", "chi002"]
    assert par_blocked["status"] == "blocked"
    assert par_blocked["blocked_by"] == ["chi001", "chi002"]
    assert dep_blocked["status"] == "blocked"
    assert dep_blocked["blocked_by"] == ["chi001"]

    # When chi001 finishes deliver
    wio.commit(
        "feat: deliver chi001\n\n"
        "Wio-Work: chi001\nWio-Action: deliver\nWio-Stage: architecture\n\n"
        "Wio-Work: chi001\nWio-Action: deliver\nWio-Stage: architecture-review\n"
        "Wio-Result: pass\nWio-Judge: agent",
        empty=True,
    )
    chi1_done = json.loads(wio.run(["next", "chi001", "--json"]).stdout)
    ready_after = json.loads(wio.run(["next", "--json"]).stdout)

    # Then chi001 is done and dep001 unblocks in parallel with chi002
    assert chi1_done["status"] == "done"
    assert [i["work_id"] for i in ready_after] == ["chi002", "dep001"]


@pytest.mark.channels(Channel.CLI)
def test_reverted_commit_drops_stage_and_revert_of_revert_restores_it(wio: Wio) -> None:
    """AC-2: reverting a commit drops its trailers; reverting the revert restores."""
    # Given a Work with define passed and architecture recorded on a commit
    _init_repo(wio)
    wio.put(".agents/wio/works/one/README.md", _contract("aaa111", "One"))
    wio.commit(
        "docs: define\n\n"
        "Wio-Work: aaa111\nWio-Action: define\nWio-Stage: define\n\n"
        "Wio-Work: aaa111\nWio-Action: define\nWio-Stage: review-contract\n"
        "Wio-Result: pass\nWio-Judge: human"
    )
    wio.put("src.txt", b"v1\n")
    wio.commit(
        "feat: architecture\n\n"
        "Wio-Work: aaa111\nWio-Action: deliver\nWio-Stage: architecture"
    )
    arch_sha = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()

    # When that commit is reverted with git revert
    wio.driver.git(["revert", "--no-edit", arch_sha])
    revert_sha = wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()
    after_revert = json.loads(wio.run(["next", "aaa111", "--json"]).stdout)

    # Then architecture is proposed again
    assert after_revert["stage"] == "architecture"

    # When the revert commit itself is reverted
    wio.driver.git(["revert", "--no-edit", revert_sha])
    after_restore = json.loads(wio.run(["next", "aaa111", "--json"]).stdout)

    # Then architecture is restored and architecture-review is proposed
    assert after_restore["stage"] == "architecture-review"
