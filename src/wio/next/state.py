# SPDX-License-Identifier: Apache-2.0
"""Evaluate Work state, gate passes, staleness, and readiness for `wio next`."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from wio.models.config import Config
    from wio.next.history import EffectiveRecord

type WorkStatus = Literal["ready", "blocked", "done"]
"""Whether a Work has a ready next step, is blocked, or has finished all actions."""


@dataclass(frozen=True)
class WorkSummary:
    """Immutable view of one active Work needed to evaluate its next step.

    Attributes:
        id: The 6-character Work id.
        title: The Work's heading title, or `None` when absent.
        parent_id: The parent Work's id under nesting hierarchy, or `None`.
        depends_on: Work ids this Work explicitly depends on.
        pipelines: Resolved stage tuple for each action defined on this Work.
    """

    id: str
    title: str | None
    parent_id: str | None
    depends_on: tuple[str, ...]
    pipelines: frozendict[str, tuple[str, ...]]


@dataclass(frozen=True)
class NextStep:
    """Evaluated next-step advice for one active Work.

    It is immutable.

    Attributes:
        work_id: The 6-character Work id.
        title: The Work's heading title, or `None` when absent.
        status: `"ready"`, `"blocked"`, or `"done"`.
        action: The proposed action name, or `None` when `"done"` or blocked
            before an action can be selected.
        stage: The proposed stage name, or `None` when no stage is proposed.
        gate: Whether the proposed stage is a gate, or `None` when no stage is
            proposed.
        session: Session requirement (`"any"` or `"fresh"`) of the proposed
            stage, or `None` when no stage is proposed.
        judge: Judge (`"agent"` or `"human"`) when the proposed stage is a gate,
            or `None` when the stage is not a gate or no stage is proposed.
        reason: Human-readable explanation of why this step, block, or
            completion was chosen.
        blocked_by: Sorted tuple of blocking Work ids when `status == "blocked"`,
            empty otherwise.
    """

    work_id: str
    title: str | None
    status: WorkStatus
    action: str | None
    stage: str | None
    gate: bool | None
    session: Literal["any", "fresh"] | None
    judge: Literal["agent", "human"] | None
    reason: str
    blocked_by: tuple[str, ...]


@dataclass(frozen=True)
class _RawWorkState:
    """Per-Work pipeline state before dependency and child blocking is applied.

    Attributes:
        work: The evaluated Work summary.
        done: Whether every non-on-demand action and started on-demand action
            has passed.
        delivered: Whether the Work's `deliver` action (if present) has passed.
        action: Proposed next action name, or `None` when `done`.
        stage: Proposed next stage name, or `None` when `done`.
        reason: Reason for the proposed step or completion.
    """

    work: WorkSummary
    done: bool
    delivered: bool
    action: str | None
    stage: str | None
    reason: str


def evaluate_next(
    works: Sequence[WorkSummary],
    records: Sequence[EffectiveRecord],
    config: Config,
) -> tuple[NextStep, ...]:
    """Evaluate the next action, stage, and readiness for every active Work.

    Skips unstarted `on_demand` actions (continuing any `on_demand` action
    already started in `records` until its pipeline passes), orders remaining
    actions by `after` (ties by name), evaluates gate passes (requiring
    `Wio-Judge: human` when `stage.judge == "human"`), applies `invalidated_by`
    staleness rules (direct action, `@descendants:<action>`, and
    `@dependencies:<action>`), and marks Works `blocked` on incomplete
    `depends_on` targets, dependency cycles, or incomplete children when a
    parent enters `deliver`.

    Args:
        works: Active Works with their resolved pipelines and hierarchy.
        records: Effective `Wio-*` records in oldest-to-newest order.
        config: Project configuration defining actions and stages.

    Returns:
        One `NextStep` per Work in `works`, sorted deterministically by
        `work_id`.
    """
    if not works:
        return ()
    ordered = tuple(sorted(works, key=lambda w: w.id))
    children_by_parent = _children_map(ordered)
    descendants_by_work = _descendants_map(ordered, children_by_parent)
    raw_by_id = {
        work.id: _evaluate_work(work, records, config, descendants_by_work[work.id])
        for work in ordered
    }
    return tuple(
        _build_next_step(raw_by_id[work.id], raw_by_id, children_by_parent, config)
        for work in ordered
    )


def _children_map(works: Sequence[WorkSummary]) -> dict[str, tuple[str, ...]]:
    """Map each Work id to its direct child Work ids, sorted by id.

    Args:
        works: Active Works sorted by id.

    Returns:
        Mapping from parent Work id to sorted tuple of direct child ids.
    """
    grouped: dict[str, list[str]] = {work.id: [] for work in works}
    for work in works:
        if work.parent_id is not None and work.parent_id in grouped:
            grouped[work.parent_id].append(work.id)
    return {wid: tuple(children) for wid, children in grouped.items()}


def _descendants_map(
    works: Sequence[WorkSummary],
    children_by_parent: Mapping[str, tuple[str, ...]],
) -> dict[str, frozenset[str]]:
    """Map each Work id to all of its transitive descendant Work ids.

    Args:
        works: Active Works.
        children_by_parent: Direct children mapping.

    Returns:
        Mapping from Work id to frozenset of descendant Work ids.
    """
    del works, children_by_parent
    raise NotImplementedError


def _evaluate_work(
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
) -> _RawWorkState:
    """Evaluate one Work's action pipelines, gates, and staleness.

    Args:
        work: The Work to evaluate.
        records: All effective records in oldest-to-newest order.
        config: Project configuration.
        descendants: Transitive descendant Work ids of `work`.

    Returns:
        The Work's raw state before dependency and child blocking.
    """
    del work, records, config, descendants
    raise NotImplementedError


def _build_next_step(
    raw: _RawWorkState,
    raw_by_id: Mapping[str, _RawWorkState],
    children_by_parent: Mapping[str, tuple[str, ...]],
    config: Config,
) -> NextStep:
    """Apply blocking rules and attach stage metadata to produce a `NextStep`.

    Args:
        raw: The Work's raw pipeline state.
        raw_by_id: Raw states for all active Works.
        children_by_parent: Direct children mapping.
        config: Project configuration.

    Returns:
        The final `NextStep` for `raw.work`.
    """
    del raw, raw_by_id, children_by_parent, config
    raise NotImplementedError
