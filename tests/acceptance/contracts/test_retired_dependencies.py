# SPDX-License-Identifier: Apache-2.0
"""Acceptance test stubs for Work `2z2m1n` (retired delivered dependencies)."""

from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

pytestmark = [
    pytest.mark.channels(Channel.CLI),
    pytest.mark.skip(reason="Pending wiring and implementation"),
]


def test_retired_dependency_delivered_in_commit_history_passes(wio: Wio) -> None:
    """AC-1: retired Work delivered via folded squash commit passes check."""
    # Given retired `A` completed `deliver` in commit history and `B` depends on `A`
    # When `wio contracts check` runs
    # Then it exits 0 with no diagnostic for `A`
    _ = wio


def test_custom_dependency_action_name_passes_without_hardcoding(wio: Wio) -> None:
    """AC-1: non-default `@dependencies:ship` action passes without `deliver`."""
    # Given action `ship` waiting on `@dependencies:ship` and retired `A` completing it
    # When `wio contracts check` runs
    # Then `B`'s dependency on `A` passes
    _ = wio


def test_multiple_required_dependency_actions_fail_when_one_is_incomplete(
    wio: Wio,
) -> None:
    """AC-1: requiring both `design` and `ship` fails when only `design` completed."""
    # Given `B` requiring `design` and `ship`, and retired `A` completing only `design`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_dependent_without_dependencies_after_reports_not_a_work(wio: Wio) -> None:
    """AC-1: absent dependency fails when no `@dependencies:` ref is configured."""
    # Given `B` with no `@dependencies:<action>` in its actions and `depends_on = ["A"]`
    # When `wio contracts check` runs
    # Then it exits 1 and reports `The dependency `A` is not a Work`
    _ = wio


def test_active_dependencies_and_cycle_detection_stay_unchanged(wio: Wio) -> None:
    """AC-1: active Works with cycles or incomplete dependencies behave as before."""
    # Given active Works `A` and `B` forming a dependency cycle
    # When `wio contracts check` runs
    # Then cycle reporting behaves identically without treating active Works as retired
    _ = wio


def test_unconfirmed_human_gate_is_bypassed_without_wio_auto(wio: Wio) -> None:
    """AC-2: unconfirmed human gate bypasses even when `WIO_AUTO` is unset."""
    # Given retired `A` passing stages before a human gate with `WIO_AUTO` unset
    # When `wio contracts check` runs
    # Then `B`'s dependency on `A` passes
    _ = wio


def test_explicit_non_pass_human_gate_blocks_satisfaction(wio: Wio) -> None:
    """AC-2: latest effective `fail` or `unknown` on a human gate fails the check."""
    # Given retired `A` whose latest human gate record has `Wio-Result: fail`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_unpassed_agent_judged_gate_is_not_bypassed(wio: Wio) -> None:
    """AC-2: missing pass on a `judge = "agent"` gate fails the check."""
    # Given retired `A` missing an effective pass on an agent-judged gate
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_delivery_landed_on_completion_ref_passes(wio: Wio) -> None:
    """AC-3: retired dependency passes when matching evidence landed on ref."""
    # Given `completion_ref` containing `A`'s completion commit and `HEAD` based on it
    # When `wio contracts check` runs
    # Then `B`'s dependency on `A` passes
    _ = wio


def test_delivery_unlanded_on_completion_ref_fails_with_ref_name(wio: Wio) -> None:
    """AC-3: unlanded completion fails naming `A`, action, and `completion_ref`."""
    # Given `A` complete at `HEAD` but not landed on `refs/remotes/origin/main`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error naming `A`, the action, and the ref
    _ = wio


def test_unavailable_completion_ref_fails_identifying_work_and_ref(wio: Wio) -> None:
    """AC-3: missing configured `completion_ref` fails identifying `A` and the ref."""
    # Given `A` complete at `HEAD` and a configured `completion_ref` absent locally
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error identifying `A` and the unavailable ref
    _ = wio


def test_zero_record_completion_does_not_satisfy_completion_ref(wio: Wio) -> None:
    """AC-3: human-gate-only pipeline with zero records for `A` fails."""
    # Given a human-gate-only pipeline with `completion_ref` and zero records for `A`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_delivery_reverted_on_completion_ref_fails_naming_ref(wio: Wio) -> None:
    """AC-3: revert of completion commit on `completion_ref` fails naming the ref."""
    # Given `A`'s completion commit reverted on `completion_ref`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A` naming `completion_ref`
    _ = wio


def test_unknown_id_and_unborn_head_report_not_a_work(wio: Wio) -> None:
    """AC-4: unknown id with no history records reports not a Work."""
    # Given active `B` depending on `ghost1` with no history records
    # When `wio contracts check` runs (text and `--json`)
    # Then it exits 1 and reports `The dependency `ghost1` is not a Work`
    _ = wio


def test_reverted_delivery_at_head_fails(wio: Wio) -> None:
    """AC-4: reverted qualifying delivery commit at `HEAD` fails the check."""
    # Given `A`'s delivery commit reverted at `HEAD`
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_partial_delivery_and_invalidated_run_fail(wio: Wio) -> None:
    """AC-4: partial delivery or `invalidated_by` record without redelivery fails."""
    # Given retired `A` with only an early stage or an effective `amend` after delivery
    # When `wio contracts check` runs
    # Then it exits 1 and reports an error on `B` for `A`
    _ = wio


def test_mismatched_workflow_history_guides_removing_stale_dependency(wio: Wio) -> None:
    """AC-4: older-workflow records suggest removing `A` from `depends_on`."""
    # Given retired `A` with non-reverted records under an older action/pipeline
    # When `wio contracts check` runs
    # Then it exits 1 and suggests removing `A` from `depends_on`
    _ = wio
