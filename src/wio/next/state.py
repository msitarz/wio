# SPDX-License-Identifier: Apache-2.0
"""Evaluate Work state, gate passes, staleness, and readiness for `wio next`."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Sequence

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
        judge: Judge (`"agent"` or `"human"`) of the proposed stage when it is
            a gate (or `"agent"` / `"human"` from config), or `None` when no
            stage is proposed.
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
    del works, records, config
    raise NotImplementedError
