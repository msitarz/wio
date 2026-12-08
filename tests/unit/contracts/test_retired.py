# SPDX-License-Identifier: Apache-2.0
"""Unit test stubs for retired-dependency verification in `wio.contracts`."""

import pytest

pytestmark = pytest.mark.skip(reason="Pending wiring and implementation")


def test_required_dependency_actions_derives_custom_actions() -> None:
    """AC-1: derives distinct `@dependencies:<action>` names from resolved actions."""
    # Given resolved actions with custom `@dependencies:` refs in `after`
    # When required dependency actions are derived
    # Then distinct dependency action names are returned in first-seen order


def test_required_dependency_actions_ignores_removed_and_same_work_refs() -> None:
    """AC-1: skips removed actions, same-work refs, and `@descendants:` refs."""
    # Given resolved actions with removed entries, plain refs, and `@descendants:` refs
    # When required dependency actions are derived
    # Then only non-removed `@dependencies:<action>` targets are returned


def test_candidate_pipelines_gathers_valid_templates_and_defaults() -> None:
    """AC-1: collects distinct resolved stage tuples from templates and defaults."""
    # Given valid template action maps and `[works.defaults.actions]` with presets
    # When candidate pipelines are collected for a required action
    # Then distinct non-empty stage tuples are returned in first-seen order


def test_retired_dependency_diagnostic_maps_every_outcome_variant() -> None:
    """AC-3/AC-4: maps `RetiredOutcome` variants to `None` or actionable errors."""
    # Given each `RetiredOutcome` variant
    # When diagnostics are formatted for a dependent Work
    # Then `Satisfied` returns `None` and each failure returns the expected error


def test_check_works_passes_for_satisfied_retired_dependency() -> None:
    """AC-1: absent `depends_on` id passes when every required action is satisfied."""
    # Given an active Work depending on a retired id and a checker returning `Satisfied`
    # When `check_works` validates the Works
    # Then no diagnostic is reported for the retired dependency


def test_check_works_reports_not_a_work_without_dependencies_after() -> None:
    """AC-1: absent `depends_on` id fails when no `@dependencies:` ref exists."""
    # Given an active Work with no `@dependencies:<action>` in its resolved actions
    # When `check_works` validates an absent `depends_on` id
    # Then it reports `The dependency `<id>` is not a Work` at the dependent's path


def test_check_works_reports_multiple_required_actions_when_one_fails() -> None:
    """AC-1: fails when a retired dependency satisfies one action but not another."""
    # Given a dependent requiring `design` and `ship`, where `ship` is unsatisfied
    # When `check_works` validates the Works
    # Then an error diagnostic is emitted for the unsatisfied action


def test_check_works_preserves_active_dependencies_and_cycles() -> None:
    """AC-1: active dependencies and cycles behave identically to existing check."""
    # Given active Works forming a cycle and an active incomplete dependency
    # When `check_works` validates the Works
    # Then active-graph and cycle diagnostics are unchanged and history is not queried
