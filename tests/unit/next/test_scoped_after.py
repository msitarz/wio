# SPDX-License-Identifier: Apache-2.0
"""Unit tests for action-scoped `@dependencies:` and `@descendants:` in `wio next`."""

import pytest

_SKIP = pytest.mark.skip(reason="architecture stub: pending implementation")


@_SKIP
def test_action_without_dependencies_ref_is_not_blocked_by_depends_on() -> None:
    """AC-2: an earlier action without `@dependencies:` is ready on a dependent Work."""
    # Given Work B with depends_on = ["A"], define without @dependencies:,
    # and A not delivered
    # When evaluate_next runs while B has not completed define
    # Then B is ready at its next define stage


@_SKIP
def test_action_with_dependencies_ref_blocks_until_target_complete() -> None:
    """AC-2: `@dependencies:<target>` blocks until every dep completes `<target>`."""
    # Given Work B with depends_on = ["A"] entering deliver
    # (after = ["define", "@dependencies:deliver"])
    # When evaluate_next runs before and after A completes deliver
    # Then B is blocked by ("A",) before, and ready at deliver's first stage after


@_SKIP
def test_depends_on_cycle_blocks_with_sorted_ids_on_scoped_action() -> None:
    """AC-2: a `depends_on` cycle entering `@dependencies:` blocks with sorted ids."""
    # Given Works A and B with mutual depends_on both entering deliver
    # When evaluate_next runs
    # Then both are blocked with sorted blocked_by ids


@_SKIP
def test_action_with_descendants_ref_blocks_without_hardcoding_deliver() -> None:
    """AC-3: `@descendants:<target>` blocks a parent for any action name."""
    # Given parent P, child C, and action `ship` with `@descendants:ship` in after
    # When evaluate_next runs during define, on entering ship, and after C finishes
    # Then P is ready in define, blocked by ("C",) in ship, and ready after C finishes
