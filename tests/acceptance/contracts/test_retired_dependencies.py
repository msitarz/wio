# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for Work `2z2m1n` (retired delivered dependencies)."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

pytestmark = pytest.mark.channels(Channel.CLI)

_PASSES = "The contracts pass.\n"
_WORK_B_PATH = ".agents/wio/works/b/README.md"

_BASE_CONFIG = b"""\
[works]
hierarchy = "nesting"

[trailers]
reader = "scan"

[actions.deliver]
description = "Deliver"
after = ["@dependencies:deliver"]
invalidated_by = ["amend"]

[actions.amend]
on_demand = true
description = "Amend"

[stages.build]
goal = "Build"

[stages.review]
gate = true
goal = "Review"

[stages.confirm]
gate = true
judge = "human"

[works.defaults.actions]
deliver = ["build", "review", "confirm"]
amend = ["build"]
"""

_REF_CONFIG = b"""\
[trailers]
reader = "scan"

[actions.deliver]
description = "Deliver"
after = ["@dependencies:deliver"]
completion_ref = "refs/remotes/origin/main"

[stages.build]
goal = "Build"

[stages.confirm]
gate = true
judge = "human"

[works.defaults.actions]
deliver = ["build", "confirm"]
"""


def _work(work_id: str, *, depends_on: str = "[]") -> bytes:
    """Build a minimal valid Work contract."""
    return (
        f'<!-- wio\nid = "{work_id}"\nroots = []\ndepends_on = {depends_on}\n-->\n'
        f"\n# Work {work_id}\n"
    ).encode()


_BASE_PIPELINE = "build, review, confirm"
_REF_PIPELINE = "build, confirm"


def _rec(
    work_id: str,
    action: str,
    stage: str,
    *,
    pipeline: str | None = None,
    result: str | None = None,
    judge: str | None = None,
) -> str:
    """Build one `Wio-*` record block."""
    fields = (
        ("Wio-Work", work_id),
        ("Wio-Action", action),
        ("Wio-Pipeline", pipeline),
        ("Wio-Stage", stage),
        ("Wio-Result", result),
        ("Wio-Judge", judge),
    )
    return "\n".join(f"{key}: {value}" for key, value in fields if value is not None)


def _deliver_records(
    pipeline: str = _BASE_PIPELINE, *, confirm: str | None = None
) -> tuple[str, ...]:
    """Build build + review-pass records for `aaa111` with an optional confirm gate."""
    records = [
        _rec("aaa111", "deliver", "build", pipeline=pipeline),
        _rec(
            "aaa111",
            "deliver",
            "review",
            pipeline=pipeline,
            result="pass",
            judge="agent",
        ),
    ]
    if confirm is not None:
        records.append(
            _rec(
                "aaa111",
                "deliver",
                "confirm",
                pipeline=pipeline,
                result=confirm,
                judge="human",
            )
        )
    return tuple(records)


def _template(stages: list[str]) -> bytes:
    """Build a valid Work template declaring `deliver` stages."""
    rendered = ", ".join(f'"{stage}"' for stage in stages)
    return (
        '<!-- wio\ndescription = "Template"\n'
        f"[actions]\ndeliver = [{rendered}]\n-->\n\n# Template\n"
    ).encode()


def _setup_repo(wio: Wio, config: bytes = _BASE_CONFIG, *, commit: bool = True) -> None:
    """Create a git repository configured for retired-dependency scenarios."""
    wio.put(".agents/wio/config.toml", config)
    wio.driver.git(["init", "-b", "main"])
    for key, value in (("user.name", "Test"), ("user.email", "test@example.com")):
        wio.driver.git(["config", key, value])
    if commit:
        wio.commit("chore: init config")


def _commit_records(
    wio: Wio,
    subject: str,
    *records: str,
    file_content: bytes = b"a\n",
) -> str:
    """Write a file, commit with folded `Wio-*` records, and return the commit SHA."""
    wio.put("src.txt", file_content)
    body = "\n\n".join(records)
    wio.commit(f"{subject}\n\n{body}")
    return wio.driver.git(["rev-parse", "HEAD"]).stdout.strip()


def _add_dependent_b(wio: Wio, dep_id: str = "aaa111") -> None:
    """Add active Work `bbb222` depending on `dep_id`."""
    wio.put(_WORK_B_PATH, _work("bbb222", depends_on=f'["{dep_id}"]'))


def _update_ref(wio: Wio, ref: str, target: str = "HEAD") -> None:
    """Point `ref` at `target`'s commit SHA."""
    sha = wio.driver.git(["rev-parse", target]).stdout.strip()
    wio.driver.git(["update-ref", ref, sha])


def _passed(output: object) -> bool:
    """Return whether a `contracts check` output exited 0 with `_PASSES`."""
    return (
        getattr(output, "stdout", None),
        getattr(output, "stderr", None),
        getattr(output, "exit_code", None),
    ) == (_PASSES, "", 0)


def _failed_with(output: object, *tokens: str) -> bool:
    """Return whether a `contracts check` output exited 1 with every token in stdout."""
    exit_code: int = getattr(output, "exit_code", -1)
    stdout: str = getattr(output, "stdout", "")
    return exit_code == 1 and all(token in stdout for token in tokens)


def test_retired_dependency_delivered_in_commit_history_passes(wio: Wio) -> None:
    """AC-1: retired Work delivered via folded squash commit passes check."""
    # Given retired `aaa111` completed `deliver` via folded squash commit and `bbb222`
    # depends on it
    _setup_repo(wio)
    _commit_records(wio, "feat: deliver aaa111 (#1)", *_deliver_records(confirm="pass"))
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 0 with no diagnostic
    assert (output.stdout, output.stderr, output.exit_code) == (_PASSES, "", 0)


def test_custom_dependency_action_name_passes_without_hardcoding(wio: Wio) -> None:
    """AC-1: non-default `@dependencies:ship` action passes without `deliver`."""
    # Given a config with only action `ship` waiting on `@dependencies:ship`
    config = b"""\
[trailers]
reader = "scan"

[actions.ship]
description = "Ship"
after = ["@dependencies:ship"]

[stages.build]
goal = "Build"

[works.defaults.actions]
ship = ["build"]
"""
    _setup_repo(wio, config)
    _commit_records(
        wio, "feat: ship aaa111", _rec("aaa111", "ship", "build", pipeline="build")
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then `bbb222`'s dependency on `aaa111` passes without any `deliver` action
    assert (output.stdout, output.stderr, output.exit_code) == (_PASSES, "", 0)


def test_multiple_required_dependency_actions_fail_when_one_is_incomplete(
    wio: Wio,
) -> None:
    """AC-1: requiring both `design` and `ship` fails when only `design` completed."""
    # Given `bbb222` requiring `design` and `ship`, and retired `aaa111` completing
    # only `design`
    config = b"""\
[trailers]
reader = "scan"

[actions.design]
description = "Design"
after = ["@dependencies:design"]

[actions.ship]
description = "Ship"
after = ["design", "@dependencies:ship"]

[stages.build]
goal = "Build"

[works.defaults.actions]
design = ["build"]
ship = ["build"]
"""
    _setup_repo(wio, config)
    _commit_records(
        wio,
        "docs: design aaa111",
        _rec("aaa111", "design", "build", pipeline="build"),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111` and `ship`
    assert output.exit_code == 1
    assert all(token in output.stdout for token in (_WORK_B_PATH, "aaa111", "ship"))


def test_dependent_without_dependencies_after_reports_not_a_work(wio: Wio) -> None:
    """AC-1: absent dependency fails when no `@dependencies:` ref is configured."""
    # Given `bbb222` with no `@dependencies:<action>` in its actions
    config = b"""\
[trailers]
reader = "scan"

[actions.deliver]
description = "Deliver"

[stages.build]
goal = "Build"

[works.defaults.actions]
deliver = ["build"]
"""
    _setup_repo(wio, config)
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline="build"),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports `The dependency `aaa111` is not a Work`
    assert output.exit_code == 1
    assert (
        output.stdout
        == f"error: {_WORK_B_PATH}: The dependency `aaa111` is not a Work\n"
    )


def test_active_dependencies_and_cycle_detection_stay_unchanged(wio: Wio) -> None:
    """AC-1: active Works with cycles or incomplete dependencies behave as before."""
    # Given active Works `aaa111` and `bbb222` forming a dependency cycle
    _setup_repo(wio)
    wio.put(".agents/wio/works/a/README.md", _work("aaa111", depends_on='["bbb222"]'))
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then cycle reporting behaves identically without treating active Works as retired
    assert output.exit_code == 1
    assert "Dependency cycle:" in output.stdout


def test_unconfirmed_human_gate_is_bypassed_without_wio_auto(wio: Wio) -> None:
    """AC-2: unconfirmed human gate bypasses even when `WIO_AUTO` is unset."""
    # Given retired `aaa111` passing stages before a human gate with `WIO_AUTO` unset
    _setup_repo(wio)
    _commit_records(wio, "feat: deliver aaa111", *_deliver_records())
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then `bbb222`'s dependency on `aaa111` passes
    assert _passed(output)


def test_explicit_non_pass_human_gate_blocks_satisfaction(wio: Wio) -> None:
    """AC-2: latest effective `fail` or `unknown` on a human gate fails the check."""
    # Given retired `aaa111` whose latest human gate record has `Wio-Result: fail`
    _setup_repo(wio)
    _commit_records(wio, "feat: deliver aaa111", *_deliver_records(confirm="fail"))
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111`
    assert _failed_with(output, _WORK_B_PATH, "aaa111")


def test_unpassed_agent_judged_gate_is_not_bypassed(wio: Wio) -> None:
    """AC-2: missing pass on a `judge = "agent"` gate fails the check."""
    # Given retired `aaa111` missing an effective pass on an agent-judged gate
    _setup_repo(wio)
    _commit_records(
        wio,
        "feat: build aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_BASE_PIPELINE),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111`
    assert _failed_with(output, _WORK_B_PATH, "aaa111")


def test_delivery_landed_on_completion_ref_passes(wio: Wio) -> None:
    """AC-3: retired dependency passes when matching evidence landed on ref."""
    # Given `completion_ref` containing `aaa111`'s commit and `HEAD` based on it
    _setup_repo(wio, _REF_CONFIG)
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_REF_PIPELINE),
    )
    _update_ref(wio, "refs/remotes/origin/main")
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then `bbb222`'s dependency on `aaa111` passes
    assert _passed(output)


def test_delivery_unlanded_on_completion_ref_fails_with_ref_name(wio: Wio) -> None:
    """AC-3: unlanded completion fails naming `aaa111`, action, and `completion_ref`."""
    # Given `aaa111` complete at `HEAD` but not landed on `refs/remotes/origin/main`
    _setup_repo(wio, _REF_CONFIG)
    _update_ref(wio, "refs/remotes/origin/main")
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_REF_PIPELINE),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and names `aaa111`, `deliver`, and `refs/remotes/origin/main`
    assert _failed_with(
        output, _WORK_B_PATH, "aaa111", "deliver", "refs/remotes/origin/main"
    )


def test_unavailable_completion_ref_fails_identifying_work_and_ref(wio: Wio) -> None:
    """AC-3: missing configured `completion_ref` fails identifying `aaa111` and ref."""
    # Given `aaa111` complete at `HEAD` and `refs/remotes/origin/main` absent locally
    _setup_repo(wio, _REF_CONFIG)
    _add_dependent_b(wio)
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_REF_PIPELINE),
    )

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and identifies `aaa111` and the unavailable ref
    assert _failed_with(output, _WORK_B_PATH, "aaa111", "refs/remotes/origin/main")


def test_zero_record_completion_does_not_satisfy_completion_ref(wio: Wio) -> None:
    """AC-3: human-gate-only pipeline with zero records for `aaa111` fails."""
    # Given a human-gate-only pipeline with `completion_ref` and zero records
    config = b"""\
[trailers]
reader = "scan"

[actions.deliver]
description = "Deliver"
after = ["@dependencies:deliver"]
completion_ref = "refs/remotes/origin/main"

[stages.confirm]
gate = true
judge = "human"

[works.defaults.actions]
deliver = ["confirm"]
"""
    _setup_repo(wio, config)
    _update_ref(wio, "refs/remotes/origin/main")
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111`
    assert _failed_with(output, _WORK_B_PATH, "aaa111")


def test_delivery_reverted_on_completion_ref_fails_naming_ref(wio: Wio) -> None:
    """AC-3: revert of completion commit on `completion_ref` fails naming the ref."""
    # Given `aaa111`'s completion commit reverted on `refs/remotes/origin/main`
    _setup_repo(wio, _REF_CONFIG)
    delivered_sha = _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_REF_PIPELINE),
    )
    wio.driver.git(["checkout", "-b", "feature"])
    _add_dependent_b(wio)
    wio.driver.git(["checkout", "main"])
    wio.driver.git(["revert", "--no-edit", delivered_sha])
    _update_ref(wio, "refs/remotes/origin/main", "main")
    wio.driver.git(["checkout", "feature"])

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111` naming the ref
    assert _failed_with(output, _WORK_B_PATH, "aaa111", "refs/remotes/origin/main")


def test_unknown_id_and_unborn_head_report_not_a_work(wio: Wio) -> None:
    """AC-4: unknown id with no history records (unborn `HEAD`) reports not a Work."""
    # Given an unborn `HEAD` with no commits and active `bbb222` depending on `ghost1`
    _setup_repo(wio, commit=False)
    _add_dependent_b(wio, "ghost1")

    # When `wio contracts check` runs in text and JSON
    text = wio.run(["contracts", "check"])
    as_json = wio.run(["contracts", "check", "--json"])

    # Then both exit 1 and report `The dependency `ghost1` is not a Work`
    expected = "The dependency `ghost1` is not a Work"
    assert text.exit_code == 1
    assert text.stdout == f"error: {_WORK_B_PATH}: {expected}\n"
    assert as_json.exit_code == 1
    assert json.loads(as_json.stdout) == [
        {"severity": "error", "where": _WORK_B_PATH, "message": expected}
    ]


def test_reverted_delivery_at_head_fails(wio: Wio) -> None:
    """AC-4: reverted qualifying delivery commit at `HEAD` fails the check."""
    # Given `aaa111`'s delivery commit reverted at `HEAD`
    _setup_repo(wio)
    delivered_sha = _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_BASE_PIPELINE),
        _rec(
            "aaa111",
            "deliver",
            "review",
            pipeline=_BASE_PIPELINE,
            result="pass",
            judge="agent",
        ),
    )
    wio.driver.git(["revert", "--no-edit", delivered_sha])
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111`
    assert _failed_with(output, _WORK_B_PATH, "aaa111")


def test_partial_delivery_and_invalidated_run_fail(wio: Wio) -> None:
    """AC-4: partial delivery or `invalidated_by` record without redelivery fails."""
    # Given retired `aaa111` whose completed delivery was invalidated by `amend`
    _setup_repo(wio)
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline=_BASE_PIPELINE),
        _rec(
            "aaa111",
            "deliver",
            "review",
            pipeline=_BASE_PIPELINE,
            result="pass",
            judge="agent",
        ),
    )
    _commit_records(
        wio,
        "docs: amend aaa111",
        _rec("aaa111", "amend", "build", pipeline="build"),
        file_content=b"amended\n",
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and reports an error on `bbb222` for `aaa111`
    assert _failed_with(output, _WORK_B_PATH, "aaa111")


def test_mismatched_workflow_history_guides_removing_stale_dependency(wio: Wio) -> None:
    """AC-4: older-workflow records suggest removing `aaa111` from `depends_on`."""
    # Given retired `aaa111` with non-reverted records under an older action name
    _setup_repo(wio)
    _commit_records(wio, "feat: old deliver", _rec("aaa111", "delivering", "build"))
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and suggests removing `aaa111` from `depends_on`
    assert _failed_with(
        output,
        _WORK_B_PATH,
        "aaa111",
        "deliver",
        "remove `aaa111` from `depends_on`",
    )


def test_per_contract_action_override_passes_via_recorded_pipeline(wio: Wio) -> None:
    """AC-5: per-contract `[actions]` override passes without matching any template."""
    # Given templates requiring `build, review, confirm` and retired `aaa111`
    # recorded with `Wio-Pipeline: build, confirm`
    _setup_repo(wio)
    wio.put(
        ".agents/wio/templates/default.md",
        _template(["build", "review", "confirm"]),
    )
    _commit_records(
        wio,
        "feat: deliver aaa111",
        _rec("aaa111", "deliver", "build", pipeline="build, confirm"),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 0 with `The contracts pass.`
    assert _passed(output)


def test_premature_retirement_fails_despite_lighter_template(wio: Wio) -> None:
    """AC-5: partial records under a fuller `Wio-Pipeline` fail despite light tpl."""
    # Given a repo with 5-stage full and 3-stage minimal templates and `aaa111`
    # partial records carrying the 5-stage `Wio-Pipeline`
    config = (
        _BASE_CONFIG
        + b"\n[stages.docs]\ngoal = 'Docs'\n\n"
        + b"[stages.docs-review]\ngate = true\ngoal = 'Docs review'\n"
    )
    _setup_repo(wio, config)
    full_stages = ["build", "review", "docs", "docs-review", "confirm"]
    wio.put(".agents/wio/templates/full.md", _template(full_stages))
    wio.put(
        ".agents/wio/templates/minimal.md",
        _template(["build", "review", "confirm"]),
    )
    full = ", ".join(full_stages)
    _commit_records(wio, "feat: partial aaa111", *_deliver_records(pipeline=full))
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it fails on `bbb222` for `aaa111` and `deliver` mentioning recorded pipeline
    assert _failed_with(output, _WORK_B_PATH, "aaa111", "deliver", "recorded pipeline")
    assert "current pipelines" not in output.stdout


def test_missing_wio_pipeline_fails_without_template_fallback(wio: Wio) -> None:
    """AC-5: retired records lacking `Wio-Pipeline` fail without template fallback."""
    # Given retired `aaa111` with legacy records omitting `Wio-Pipeline`
    _setup_repo(wio)
    _commit_records(
        wio,
        "feat: legacy deliver aaa111",
        _rec("aaa111", "deliver", "build"),
        _rec("aaa111", "deliver", "review", result="pass", judge="agent"),
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it exits 1 and never falls back to default or template pipelines
    assert _failed_with(output, _WORK_B_PATH, "aaa111", "deliver", "recorded pipeline")


def test_redelivery_after_invalidation_uses_latest_fresh_recorded_pipeline(
    wio: Wio,
) -> None:
    """AC-5: pipeline updated after `invalidated_by` resolves from fresh run."""
    # Given `aaa111` delivered under 3 stages, amended, then re-delivered under 2
    _setup_repo(wio)
    _commit_records(
        wio,
        "feat: first deliver",
        _rec("aaa111", "deliver", "build", pipeline=_BASE_PIPELINE),
    )
    _commit_records(
        wio,
        "docs: amend",
        _rec("aaa111", "amend", "build", pipeline="build"),
        file_content=b"amended\n",
    )
    _commit_records(
        wio,
        "feat: redeliver",
        _rec("aaa111", "deliver", "build", pipeline="build, confirm"),
        file_content=b"redelivered\n",
    )
    _add_dependent_b(wio)

    # When `wio contracts check` runs
    output = wio.run(["contracts", "check"])

    # Then it resolves `("build", "confirm")` from the fresh run and passes
    assert _passed(output)
