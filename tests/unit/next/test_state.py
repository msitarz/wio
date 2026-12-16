# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.next.state`."""

from wio.models.config import Action, Config, Stage
from wio.models.frozen import freeze
from wio.next.history import EffectiveRecord
from wio.next.state import NextStep, WorkSummary, evaluate_next


def _config() -> Config:
    """Build a minimal workflow config with define, deliver, and amend."""
    return Config(
        actions=freeze(
            {
                "define": Action(description="Define"),
                "deliver": Action(
                    description="Deliver",
                    after=("define", "@dependencies:deliver", "@descendants:deliver"),
                    invalidated_by=(
                        "define",
                        "amend",
                        "@descendants:deliver",
                        "@dependencies:deliver",
                    ),
                ),
                "amend": Action(description="Amend", on_demand=True),
            }
        ),
        stages=freeze(
            {
                "define": Stage(goal="Define contract"),
                "review-contract": Stage(
                    goal="Review contract",
                    gate=True,
                    judge="human",
                    session="fresh",
                ),
                "architecture": Stage(goal="Write boundaries"),
                "architecture-review": Stage(
                    goal="Review boundaries",
                    gate=True,
                    session="fresh",
                ),
                "amend": Stage(goal="Amend contract"),
                "review-amendment": Stage(
                    goal="Review amendment",
                    gate=True,
                    judge="human",
                    session="fresh",
                ),
            }
        ),
    )


def _leaf(
    work_id: str,
    *,
    title: str = "Leaf",
    parent_id: str | None = None,
    depends_on: tuple[str, ...] = (),
) -> WorkSummary:
    """Build a leaf `WorkSummary` with define, deliver, and amend pipelines."""
    return WorkSummary(
        id=work_id,
        title=title,
        parent_id=parent_id,
        depends_on=depends_on,
        pipelines=freeze(
            {
                "define": ("define", "review-contract"),
                "deliver": ("architecture", "architecture-review"),
                "amend": ("amend", "review-amendment"),
            }
        ),
    )


def _rec(
    work_id: str,
    action: str,
    stage: str,
    result: str | None = None,
    judge: str | None = None,
    *,
    commit_char: str = "1",
) -> EffectiveRecord:
    """Build one `EffectiveRecord` with a synthetic 40-char commit SHA."""
    return EffectiveRecord(commit_char * 40, work_id, action, stage, result, judge)


def _defined(work_id: str) -> tuple[EffectiveRecord, ...]:
    """Return effective records for a completed `define` action."""
    return (
        _rec(work_id, "define", "define", commit_char="1"),
        _rec(work_id, "define", "review-contract", "pass", "human", commit_char="2"),
    )


def _delivered(work_id: str) -> tuple[EffectiveRecord, ...]:
    """Return effective records for completed `define` and `deliver` actions."""
    return (
        *_defined(work_id),
        _rec(work_id, "deliver", "architecture", commit_char="3"),
        _rec(
            work_id, "deliver", "architecture-review", "pass", "agent", commit_char="4"
        ),
    )


def test_empty_works_returns_empty_tuple() -> None:
    """Evaluating no Works returns an empty tuple."""
    # Given no active Works
    # When next steps are evaluated
    steps = evaluate_next((), (), _config())

    # Then no steps are returned
    assert steps == ()


def test_unstarted_work_proposes_first_stage_with_metadata() -> None:
    """A Work with no records proposes the first stage of its earliest action."""
    # Given a single unstarted leaf Work
    work = _leaf("aaa111", title="First")

    # When next steps are evaluated
    steps = evaluate_next((work,), (), _config())

    # Then define/define is proposed with its stage metadata
    assert steps == (
        NextStep(
            work_id="aaa111",
            title="First",
            status="ready",
            action="define",
            stage="define",
            gate=False,
            session="any",
            judge=None,
            reason=steps[0].reason,
            blocked_by=(),
        ),
    )


def test_advances_through_stages_and_marks_done() -> None:
    """A Work advances past recorded stages and passed gates until done."""
    # Given a leaf Work with all define and deliver stages passed
    work = _leaf("aaa111")
    records = _delivered("aaa111")

    # When next steps are evaluated
    steps = evaluate_next((work,), records, _config())

    # Then the Work is marked done with no proposed action or stage
    assert steps[0].status == "done"
    assert steps[0].action is None
    assert steps[0].stage is None
    assert steps[0].gate is None
    assert steps[0].session is None
    assert steps[0].judge is None


def test_started_on_demand_action_continues_until_passed() -> None:
    """A started on-demand action proposes its remaining stages before moving on."""
    # Given a defined Work with amend started but review-amendment not yet passed
    work = _leaf("aaa111")
    records = (*_defined("aaa111"), _rec("aaa111", "amend", "amend", commit_char="3"))

    # When next steps are evaluated
    steps = evaluate_next((work,), records, _config())

    # Then review-amendment is proposed with human-gate metadata
    assert steps[0].status == "ready"
    assert steps[0].action == "amend"
    assert steps[0].stage == "review-amendment"
    assert steps[0].gate is True
    assert steps[0].session == "fresh"
    assert steps[0].judge == "human"


def test_gate_failure_redoes_previous_stage_and_human_gate_requires_human() -> None:
    """Failed gates redo the previous stage; human gates reject agent passes."""
    # Given a Work whose agent gate failed and another whose human gate has agent pass
    w_fail = _leaf("aaa111")
    w_human = _leaf("bbb222")
    records = (
        *_defined("aaa111"),
        _rec("aaa111", "deliver", "architecture", commit_char="3"),
        _rec(
            "aaa111",
            "deliver",
            "architecture-review",
            "fail",
            "agent",
            commit_char="4",
        ),
        _rec("bbb222", "define", "define", commit_char="5"),
        _rec("bbb222", "define", "review-contract", "pass", "agent", commit_char="6"),
    )

    # When next steps are evaluated
    steps = evaluate_next((w_human, w_fail), records, _config())

    # Then aaa111 redoes architecture and bbb222 still waits on review-contract
    assert (steps[0].work_id, steps[0].action, steps[0].stage) == (
        "aaa111",
        "deliver",
        "architecture",
    )
    assert (steps[1].work_id, steps[1].action, steps[1].stage) == (
        "bbb222",
        "define",
        "review-contract",
    )


def test_first_stage_gate_unknown_retries_same_gate() -> None:
    """A gate that is the first stage retries itself on fail or unknown."""
    # Given a Work whose action starts directly with a gate that reported unknown
    work = WorkSummary(
        id="aaa111",
        title="Gate first",
        parent_id=None,
        depends_on=(),
        pipelines=freeze({"define": ("architecture-review",)}),
    )
    records = (_rec("aaa111", "define", "architecture-review", "unknown", "agent"),)

    # When next steps are evaluated
    steps = evaluate_next((work,), records, _config())

    # Then the same gate is proposed again
    assert (steps[0].status, steps[0].action, steps[0].stage) == (
        "ready",
        "define",
        "architecture-review",
    )


def test_invalidation_resets_deliver_action() -> None:
    """A newer amend record invalidates an already-delivered action."""
    # Given a delivered Work followed by a completed amend
    work = _leaf("aaa111")
    records = (
        *_delivered("aaa111"),
        _rec("aaa111", "amend", "amend", commit_char="5"),
        _rec("aaa111", "amend", "review-amendment", "pass", "human", commit_char="6"),
    )

    # When next steps are evaluated
    steps = evaluate_next((work,), records, _config())

    # Then deliver is invalidated and restarts at architecture
    assert (steps[0].status, steps[0].action, steps[0].stage) == (
        "ready",
        "deliver",
        "architecture",
    )


def test_descendants_and_dependencies_invalidation_resets_deliver() -> None:
    """Newer descendant or dependency deliver records invalidate parent/dependent."""
    # Given a delivered parent and dependent whose child/dependency is redelivered
    parent = _leaf("par001", title="Parent")
    child = _leaf("chi001", title="Child", parent_id="par001")
    dependent = _leaf("dep001", title="Dependent", depends_on=("chi001",))
    records = (
        *_delivered("chi001"),
        *_delivered("par001"),
        *_delivered("dep001"),
        _rec("chi001", "deliver", "architecture", commit_char="7"),
        _rec(
            "chi001", "deliver", "architecture-review", "pass", "agent", commit_char="8"
        ),
    )

    # When next steps are evaluated
    steps = {
        s.work_id: s
        for s in evaluate_next((parent, child, dependent), records, _config())
    }

    # Then child is done while parent and dependent both restart deliver
    assert steps["chi001"].status == "done"
    assert (steps["par001"].status, steps["par001"].action, steps["par001"].stage) == (
        "ready",
        "deliver",
        "architecture",
    )
    assert (steps["dep001"].status, steps["dep001"].action, steps["dep001"].stage) == (
        "ready",
        "deliver",
        "architecture",
    )


def test_blocking_on_dependencies_children_and_cycles() -> None:
    """Works block on incomplete dependencies, incomplete children, and cycles."""
    # Given a parent, an incomplete child, a dependent leaf, and a 2-node cycle
    parent = _leaf("par001", title="Parent")
    child = _leaf("chi001", title="Child", parent_id="par001")
    dep = _leaf("dep001", title="Dependent", depends_on=("chi001", "ret999"))
    cyc_a = _leaf("cyc001", title="Cycle A", depends_on=("cyc002",))
    cyc_b = _leaf("cyc002", title="Cycle B", depends_on=("cyc001",))
    records = (
        *_defined("par001"),
        *_defined("dep001"),
        *_defined("cyc001"),
        *_defined("cyc002"),
    )

    # When next steps are evaluated
    steps = {
        s.work_id: s
        for s in evaluate_next((parent, child, dep, cyc_a, cyc_b), records, _config())
    }

    # Then child is ready, parent/dep/cycle works are blocked with sorted blockers
    assert steps["chi001"].status == "ready"
    assert (steps["par001"].status, steps["par001"].blocked_by) == (
        "blocked",
        ("chi001",),
    )
    assert (steps["dep001"].status, steps["dep001"].blocked_by) == (
        "blocked",
        ("chi001",),
    )
    assert (steps["cyc001"].status, steps["cyc001"].blocked_by) == (
        "blocked",
        ("cyc002",),
    )
    assert (steps["cyc002"].status, steps["cyc002"].blocked_by) == (
        "blocked",
        ("cyc001",),
    )


def test_evaluate_next_attaches_stage_next_metadata_and_normalizes_empty() -> None:
    """AC-4 wiring: `evaluate_next` resolves `next_metadata` and clears `""`."""
    # Given ready Works whose stages set non-empty and empty next_metadata
    cfg = Config(
        actions=freeze({"deliver": Action(description="Deliver")}),
        stages=freeze(
            {
                "present": Stage(goal="Present.", next_metadata="model=flash"),
                "cleared": Stage(goal="Cleared.", next_metadata=""),
            }
        ),
    )
    works = (
        WorkSummary("aaa111", "Present", None, (), freeze({"deliver": ("present",)})),
        WorkSummary("bbb222", "Cleared", None, (), freeze({"deliver": ("cleared",)})),
    )

    # When evaluate_next runs
    steps = {step.work_id: step for step in evaluate_next(works, (), cfg)}

    # Then non-empty metadata is attached and empty string normalizes to None
    assert steps["aaa111"].next_metadata == "model=flash"
    assert steps["bbb222"].next_metadata is None
