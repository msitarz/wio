# SPDX-License-Identifier: Apache-2.0
"""Unit tests for action-scoped `@dependencies:` and `@descendants:` in `wio next`."""

from wio.models.config import Action, Config, Stage
from wio.models.frozen import freeze
from wio.next.history import EffectiveRecord
from wio.next.state import WorkSummary, evaluate_next


def _config(*, action_name: str = "deliver") -> Config:
    """Build a workflow config with `define` and one scoped action."""
    return Config(
        actions=freeze(
            {
                "define": Action(description="Define"),
                action_name: Action(
                    description="Action",
                    after=(
                        "define",
                        f"@dependencies:{action_name}",
                        f"@descendants:{action_name}",
                    ),
                ),
            }
        ),
        stages=freeze(
            {
                "define": Stage(goal="Define contract"),
                "work": Stage(goal="Do work"),
            }
        ),
    )


def _work(
    work_id: str,
    *,
    parent_id: str | None = None,
    depends_on: tuple[str, ...] = (),
    action_name: str = "deliver",
) -> WorkSummary:
    """Build a `WorkSummary` with `define` and `action_name` single-stage pipelines."""
    return WorkSummary(
        id=work_id,
        title=work_id,
        parent_id=parent_id,
        depends_on=depends_on,
        pipelines=freeze({"define": ("define",), action_name: ("work",)}),
    )


def _rec(work_id: str, action: str, stage: str) -> EffectiveRecord:
    """Build one `EffectiveRecord`."""
    return EffectiveRecord("1" * 40, work_id, action, stage, None, None)


def test_action_without_dependencies_ref_is_not_blocked_by_depends_on() -> None:
    """AC-2: an earlier action without `@dependencies:` is ready on a dependent Work."""
    # Given Work B depending on incomplete Work A, while define has no @dependencies:
    work_a = _work("aaa111")
    work_b = _work("bbb222", depends_on=("aaa111",))

    # When evaluate_next runs while B has not completed define
    steps = {s.work_id: s for s in evaluate_next((work_a, work_b), (), _config())}

    # Then B is ready at define (not blocked by A)
    assert steps["bbb222"].status == "ready"
    assert (steps["bbb222"].action, steps["bbb222"].stage) == ("define", "define")
    assert steps["bbb222"].blocked_by == ()


def test_action_with_dependencies_ref_blocks_until_target_complete() -> None:
    """AC-2: `@dependencies:<target>` blocks until every dep completes `<target>`."""
    # Given Work B depending on Work A, with B defined and entering deliver
    work_a = _work("aaa111")
    work_b = _work("bbb222", depends_on=("aaa111",))
    before = (_rec("bbb222", "define", "define"),)
    after = (
        *before,
        _rec("aaa111", "define", "define"),
        _rec("aaa111", "deliver", "work"),
    )

    # When evaluate_next runs before and after A completes deliver
    steps_before = {
        s.work_id: s for s in evaluate_next((work_a, work_b), before, _config())
    }
    steps_after = {
        s.work_id: s for s in evaluate_next((work_a, work_b), after, _config())
    }

    # Then B is blocked by ("aaa111",) before, and ready at deliver/work after
    assert (steps_before["bbb222"].status, steps_before["bbb222"].blocked_by) == (
        "blocked",
        ("aaa111",),
    )
    assert steps_after["bbb222"].status == "ready"
    assert (steps_after["bbb222"].action, steps_after["bbb222"].stage) == (
        "deliver",
        "work",
    )


def test_depends_on_cycle_blocks_with_sorted_ids_on_scoped_action() -> None:
    """AC-2: a `depends_on` cycle entering `@dependencies:` blocks with sorted ids."""
    # Given Works A and B with mutual depends_on both entering deliver
    work_a = _work("aaa111", depends_on=("ccc333", "bbb222"))
    work_b = _work("bbb222", depends_on=("aaa111",))
    work_c = _work("ccc333")
    records = (
        _rec("aaa111", "define", "define"),
        _rec("bbb222", "define", "define"),
    )

    # When evaluate_next runs
    steps = {
        s.work_id: s
        for s in evaluate_next((work_a, work_b, work_c), records, _config())
    }

    # Then both cycle members are blocked with sorted blocked_by ids
    assert (steps["aaa111"].status, steps["aaa111"].blocked_by) == (
        "blocked",
        ("bbb222", "ccc333"),
    )
    assert (steps["bbb222"].status, steps["bbb222"].blocked_by) == (
        "blocked",
        ("aaa111",),
    )


def test_action_with_descendants_ref_blocks_without_hardcoding_deliver() -> None:
    """AC-3: `@descendants:<target>` blocks a parent for any action name."""
    # Given parent P, child C, and custom action `ship` with `@descendants:ship`
    cfg = _config(action_name="ship")
    parent = _work("par001", action_name="ship")
    child = _work("chi001", parent_id="par001", action_name="ship")
    in_define = ()
    in_ship = (_rec("par001", "define", "define"),)
    child_shipped = (
        *in_ship,
        _rec("chi001", "define", "define"),
        _rec("chi001", "ship", "work"),
    )

    # When evaluate_next runs during define, on entering ship, and after C finishes
    s_define = {s.work_id: s for s in evaluate_next((parent, child), in_define, cfg)}
    s_blocked = {s.work_id: s for s in evaluate_next((parent, child), in_ship, cfg)}
    s_ready = {s.work_id: s for s in evaluate_next((parent, child), child_shipped, cfg)}

    # Then P is ready in define, blocked by ("chi001",) in ship, and ready after
    assert (s_define["par001"].status, s_define["par001"].action) == (
        "ready",
        "define",
    )
    assert (s_blocked["par001"].status, s_blocked["par001"].blocked_by) == (
        "blocked",
        ("chi001",),
    )
    assert (s_ready["par001"].status, s_ready["par001"].action) == ("ready", "ship")


def test_absent_or_retired_depends_on_id_is_ignored_by_evaluate_next() -> None:
    """AC-6: `wio next` stays active-only and ignores retired/absent `depends_on`."""
    # Given active `bbb222` depending on retired/unsatisfied `aaa111`
    cfg = _config()
    work_b = _work("bbb222", depends_on=("aaa111",))
    records = (_rec("bbb222", "define", "define"),)

    # When `evaluate_next` runs with no active contract for `aaa111`
    steps = {s.work_id: s for s in evaluate_next((work_b,), records, cfg)}

    # Then `bbb222` is ready for `deliver` rather than blocked on absent `aaa111`
    assert steps["bbb222"].status == "ready"
    assert (steps["bbb222"].action, steps["bbb222"].stage) == ("deliver", "work")
