# SPDX-License-Identifier: Apache-2.0
"""Unit test stubs for the CLI adapter wiring `RetiredDeliveryChecker` to `wio.next`."""

import pytest

pytestmark = pytest.mark.skip(reason="Pending wiring and implementation")


def test_adapter_returns_no_records_for_unknown_or_unborn_head() -> None:
    """AC-4: returns `NoRecords` when `HEAD` has no non-reverted records for the id."""
    # Given an empty or unrelated first-parent history at `HEAD`
    # When `check_action` evaluates an unknown Work id
    # Then `NoRecords()` is returned without resolving any completion ref


def test_adapter_bypasses_human_gates_without_wio_auto() -> None:
    """AC-2: unconfirmed and agent-passed human gates bypass without `WIO_AUTO`."""
    # Given a pipeline ending in a `judge = "human"` gate with no confirm record
    # When `check_action` evaluates the retired Work
    # Then `Satisfied()` is returned


def test_adapter_blocks_non_pass_human_gate_and_unpassed_agent_gate() -> None:
    """AC-2: non-pass human gate or unpassed agent gate returns `Unsatisfied`."""
    # Given effective records with a failed human gate or missing agent gate pass
    # When `check_action` evaluates the retired Work
    # Then `Unsatisfied()` is returned


def test_adapter_rejects_zero_record_human_gate_only_pipeline() -> None:
    """AC-1/AC-3: zero consumed stage records never satisfy a retired dependency."""
    # Given a human-gate-only candidate pipeline and no stage records for the action
    # When `check_action` evaluates the retired Work (with or without `completion_ref`)
    # Then `NoRecords()` or `Unsatisfied()` is returned, never `Satisfied()`


def test_adapter_honors_reverts_and_invalidated_by_cutoffs() -> None:
    """AC-4: reverted delivery commits and `invalidated_by` block satisfaction."""
    # Given a reverted delivery commit or a delivery followed by an `amend`
    # When `check_action` evaluates the retired Work
    # Then the delivery does not satisfy the action


def test_adapter_verifies_completion_ref_outcomes() -> None:
    """AC-3: enforces `evaluate_action_completion` parity for `completion_ref`."""
    # Given landed, unlanded, ref-unavailable, and reverted-on-ref histories
    # When `check_action` evaluates the retired Work
    # Then `Satisfied`, `AwaitingRef`, and `RefUnavailable` are returned respectively


def test_adapter_caches_head_and_completion_ref_snapshots_per_invocation() -> None:
    """Constraint: resolves `HEAD` and each distinct `completion_ref` at most once."""
    # Given multiple `check_action` calls across different retired ids and pipelines
    # When `check_action` runs on the same checker instance
    # Then `first_parents("HEAD")` and `rev_parse(ref)` are each called at most once
