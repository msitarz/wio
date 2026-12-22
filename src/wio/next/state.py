# SPDX-License-Identifier: Apache-2.0
"""Evaluate Work state, gate passes, staleness, and readiness for `wio next`."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal

from wio.formats.after_ref import SameWorkRef, ScopedRef, parse_after_ref
from wio.formats.delivery import resolve_stage_settings
from wio.formats.schema import DEPENDENCIES_ACTION_PREFIX, DESCENDANTS_ACTION_PREFIX
from wio.models.frozen import freeze
from wio.next.history import EffectiveRecord

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from wio.models.config import Config, SessionMode, Stage
    from wio.models.records import Judge
    from wio.next.completion import RevisionSnapshots

type WorkStatus = Literal["ready", "blocked", "done"]
"""Whether a Work has a ready next step, is blocked, or has finished all actions."""

type CompletionBlockerReason = Literal[
    "local_incomplete",
    "no_stage_records",
    "ref_unavailable",
    "awaiting_ref",
]
"""Unsatisfied landing outcome blocking a dependent or terminal Work."""


@dataclass(frozen=True)
class CompletionBlocker:
    """One unsatisfied completion-ref prerequisite blocking a Work.

    Attributes:
        work_id: The 6-character producing Work id.
        action: The producing action name.
        ref: The exact configured `completion_ref`.
        reason: The unsatisfied landing outcome from completion verification.
    """

    work_id: str
    action: str
    ref: str
    reason: CompletionBlockerReason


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
class ActionEpilog:
    """Handoff instruction for a completed action or a preview before completion."""

    action: str
    instruction: str
    available: bool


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
        prolog: Configured setup instruction for the ready action, if any.
        epilogs: Up to two handoffs. An available handoff for the latest
            effective action comes first, followed by a preview for a ready
            stage that would finish its action upon success.
        completion_blockers: Sorted tuple of unsatisfied completion-ref
            prerequisites when `status == "blocked"`, empty otherwise.
        next_metadata: Free-form orchestrator metadata resolved for the active
            harness, or `None` when unset or cleared.
    """

    work_id: str
    title: str | None
    status: WorkStatus
    action: str | None
    stage: str | None
    gate: bool | None
    session: SessionMode | None
    judge: Judge | None
    reason: str
    blocked_by: tuple[str, ...]
    prolog: str | None = None
    epilogs: tuple[ActionEpilog, ...] = ()
    completion_blockers: tuple[CompletionBlocker, ...] = ()
    next_metadata: str | None = None


@dataclass(frozen=True)
class _RawWorkState:
    """Per-Work pipeline state before dependency and descendant blocking is applied.

    Attributes:
        work: The evaluated Work summary.
        done: Whether every non-on-demand action and started on-demand action
            has passed.
        completed_actions: Regular action names on `work` whose pipelines have
            passed.
        action: Proposed next action name, or `None` when `done`.
        stage: Proposed next stage name, or `None` when `done`.
        reason: Reason for the proposed step or completion.
    """

    work: WorkSummary
    done: bool
    completed_actions: frozenset[str]
    action: str | None
    stage: str | None
    reason: str


def evaluate_next(
    works: Sequence[WorkSummary],
    records: Sequence[EffectiveRecord],
    config: Config,
    *,
    auto: bool = False,
    snapshots: RevisionSnapshots | None = None,
    getenv: Callable[[str], str | None] | None = None,
) -> tuple[NextStep, ...]:
    """Evaluate the next action, stage, and readiness for every active Work.

    Skips unstarted `on_demand` actions (continuing any `on_demand` action
    already started in `records` until its pipeline passes), orders remaining
    actions by `after` (ties by name), evaluates gate passes (requiring
    `Wio-Judge: human` when `stage.judge == "human"` unless `auto` is `True`),
    applies `invalidated_by` staleness rules (direct action,
    `@descendants:<action>`, and `@dependencies:<action>`), and marks Works
    `blocked` when the proposed action's `after` lists `@dependencies:<action>`
    or `@descendants:<action>` whose target action is not yet complete on a
    dependency or descendant Work.

    Args:
        works: Active Works with their resolved pipelines and hierarchy.
        records: Effective `Wio-*` records in oldest-to-newest order.
        config: Project configuration defining actions and stages.
        auto: When `True`, bypass unconfirmed `judge = "human"` gates without
            bypassing agent-judged gates or explicit non-`pass` records.
        snapshots: Optional per-invocation revision snapshots for verifying
            configured `completion_ref` prerequisites.
        getenv: Optional environment lookup used to resolve per-harness stage
            `session` and `next_metadata` overrides.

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
        work.id: _evaluate_work(
            work, records, config, descendants_by_work[work.id], auto=auto
        )
        for work in ordered
    }
    steps = tuple(
        _build_next_step(
            raw_by_id[work.id],
            raw_by_id,
            descendants_by_work,
            config,
            snapshots=snapshots,
            auto=auto,
            getenv=getenv,
        )
        for work in ordered
    )
    if not any(action.epilog is not None for action in config.actions.values()):
        return steps
    return tuple(
        replace(
            step,
            epilogs=_epilogs(
                step,
                raw_by_id[step.work_id].work,
                records,
                config,
                descendants_by_work[step.work_id],
                auto=auto,
            ),
        )
        for step in steps
    )


def _epilogs(
    step: NextStep,
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool,
) -> tuple[ActionEpilog, ...]:
    """Return an available handoff before any preview for the proposed stage."""
    available = _available_epilog(work, records, config, descendants, auto=auto)
    preview = _epilog_preview(step, work, records, config, descendants, auto=auto)
    return tuple(epilog for epilog in (available, preview) if epilog is not None)


def _latest_fresh_action(
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
) -> str | None:
    """Find the action of the latest non-stale record in a current pipeline."""
    cutoffs = {
        action: _action_cutoff(work, action, records, config, descendants)
        for action in work.pipelines
    }
    for index in range(len(records) - 1, -1, -1):
        record = records[index]
        if (
            record.work == work.id
            and record.stage in work.pipelines.get(record.action, ())
            and index > cutoffs[record.action]
        ):
            return record.action
    return None


def _available_epilog(
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool,
) -> ActionEpilog | None:
    """Offer the latest effective action's epilog if its run is complete."""
    name = _latest_fresh_action(work, records, config, descendants)
    action = config.actions.get(name) if name is not None else None
    if name is None or action is None or action.epilog is None:
        return None
    if _handoff_complete(work, name, records, config, descendants, auto=auto):
        return ActionEpilog(name, action.epilog, available=True)
    return None


def _epilog_preview(
    step: NextStep,
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool,
) -> ActionEpilog | None:
    """Preview handoff only if a successful record would complete the action."""
    if step.status != "ready" or step.action is None or step.stage is None:
        return None
    action = config.actions.get(step.action)
    if action is None or action.epilog is None:
        return None
    success = EffectiveRecord(
        commit="",
        work=work.id,
        action=step.action,
        stage=step.stage,
        result="pass" if step.gate else None,
        judge=step.judge,
    )
    if _handoff_complete(
        work, step.action, (*records, success), config, descendants, auto=auto
    ):
        return ActionEpilog(step.action, action.epilog, available=False)
    return None


def _handoff_complete(
    work: WorkSummary,
    action: str,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool,
) -> bool:
    """Check handoff eligibility using the same stage and gate rules as readiness."""
    stages = work.pipelines[action]
    fresh = _fresh_records(work, action, records, config, descendants)
    run = _latest_cycle(fresh, stages) if config.actions[action].on_demand else fresh
    return bool(run) and _evaluate_action(stages, run, config, auto=auto) is None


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
    return {
        work.id: _collect_descendants(work.id, children_by_parent) for work in works
    }


def _collect_descendants(
    root_id: str,
    children_by_parent: Mapping[str, tuple[str, ...]],
) -> frozenset[str]:
    """Collect all transitive descendant ids below `root_id`."""
    found: set[str] = set()
    stack = list(children_by_parent.get(root_id, ()))
    while stack:
        cid = stack.pop()
        if cid not in found:
            found.add(cid)
            stack.extend(children_by_parent.get(cid, ()))
    return frozenset(found)


def _evaluate_work(
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool = False,
) -> _RawWorkState:
    """Evaluate one Work's action pipelines, gates, and staleness.

    Args:
        work: The Work to evaluate.
        records: All effective records in oldest-to-newest order.
        config: Project configuration.
        descendants: Transitive descendant Work ids of `work`.
        auto: Whether unconfirmed `judge = "human"` gates are bypassed.

    Returns:
        The Work's raw state before dependency and child blocking.
    """
    on_demand_next = _pending_on_demand(work, records, config, descendants, auto=auto)
    regular_actions = _order_actions(_regular_actions(work, config), config)
    outcomes = {
        name: _evaluate_action(
            work.pipelines[name],
            _fresh_records(work, name, records, config, descendants),
            config,
            auto=auto,
        )
        for name in regular_actions
    }
    completed = frozenset(name for name, pending in outcomes.items() if pending is None)
    if on_demand_next is not None:
        action, stage, reason = on_demand_next
        return _RawWorkState(
            work,
            done=False,
            completed_actions=completed,
            action=action,
            stage=stage,
            reason=reason,
        )
    for name in regular_actions:
        pending = outcomes[name]
        if pending is not None:
            return _RawWorkState(
                work,
                done=False,
                completed_actions=completed,
                action=name,
                stage=pending[0],
                reason=pending[1],
            )
    return _RawWorkState(
        work,
        done=True,
        completed_actions=completed,
        action=None,
        stage=None,
        reason="All actions complete.",
    )


def _regular_actions(work: WorkSummary, config: Config) -> tuple[str, ...]:
    """Return non-on-demand action names present on `work`."""
    return tuple(
        name
        for name in work.pipelines
        if not (name in config.actions and config.actions[name].on_demand)
    )


def _on_demand_names(work: WorkSummary, config: Config) -> tuple[str, ...]:
    """Return sorted on-demand action names present on `work`."""
    return tuple(
        sorted(
            name
            for name in work.pipelines
            if name in config.actions and config.actions[name].on_demand
        )
    )


def _pending_on_demand(
    work: WorkSummary,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool = False,
) -> tuple[str, str, str] | None:
    """Return `(action, stage, reason)` for the first unfinished on-demand action."""
    for name in _on_demand_names(work, config):
        stages = work.pipelines[name]
        fresh = _fresh_records(work, name, records, config, descendants)
        cycle = _latest_cycle(fresh, stages)
        pending = _evaluate_action(stages, cycle, config, auto=auto) if cycle else None
        if pending is not None:
            return (name, pending[0], pending[1])
    return None


def _latest_cycle(
    action_records: Sequence[EffectiveRecord],
    stages: Sequence[str],
) -> tuple[EffectiveRecord, ...]:
    """Slice `action_records` from the latest start of `stages[0]` onward."""
    if not action_records or not stages:
        return ()
    first_stage = stages[0]
    starts = [i for i, rec in enumerate(action_records) if rec.stage == first_stage]
    return tuple(action_records[starts[-1] :]) if starts else tuple(action_records)


def _action_deps(remaining: set[str], config: Config) -> dict[str, set[str]]:
    """Build the in-set `after` dependency map for `remaining` actions."""
    return {
        name: {
            dep
            for dep in (config.actions[name].after if name in config.actions else ())
            if dep in remaining
        }
        for name in remaining
    }


def _pick_next_action(remaining: set[str], deps: Mapping[str, set[str]]) -> str:
    """Choose the alphabetically first ready action, or smallest remaining on cycle."""
    ready = sorted(name for name in remaining if not deps[name])
    return ready[0] if ready else min(remaining)


def _order_actions(actions: Sequence[str], config: Config) -> tuple[str, ...]:
    """Order actions by `after` dependencies, breaking ties alphabetically."""
    remaining = set(actions)
    deps = _action_deps(remaining, config)
    ordered: list[str] = []
    while remaining:
        chosen = _pick_next_action(remaining, deps)
        ordered.append(chosen)
        remaining.remove(chosen)
        for pending in deps.values():
            pending.discard(chosen)
    return tuple(ordered)


def fresh_action_records(
    work_id: str,
    action_name: str,
    records: Sequence[EffectiveRecord],
    config: Config,
) -> tuple[EffectiveRecord, ...]:
    """Return post-invalidation records for `(work_id, action_name)`.

    Evaluates `invalidated_by` rules for a Work with no active descendants or
    dependency list (such as a retired Work verified from git history).

    Args:
        work_id: The Work id to filter for.
        action_name: The action name to filter for.
        records: Effective `Wio-*` records in oldest-to-newest order.
        config: Project configuration defining `invalidated_by`.

    Returns:
        Fresh effective records for `(work_id, action_name)` in oldest-first
        order.
    """
    summary = WorkSummary(work_id, None, None, (), freeze({}))
    return _fresh_records(summary, action_name, records, config, frozenset())


def _fresh_records(
    work: WorkSummary,
    action_name: str,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
) -> tuple[EffectiveRecord, ...]:
    """Return records for `(work.id, action_name)` after any invalidating record."""
    cutoff = _action_cutoff(work, action_name, records, config, descendants)
    return tuple(
        rec
        for idx, rec in enumerate(records)
        if idx > cutoff and rec.work == work.id and rec.action == action_name
    )


def _action_cutoff(
    work: WorkSummary,
    action_name: str,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
) -> int:
    """Return the index after which this action's records count."""
    action = config.actions.get(action_name)
    return (
        _invalidation_cutoff(work, action.invalidated_by, records, descendants)
        if action and action.invalidated_by
        else -1
    )


def _invalidation_cutoff(
    work: WorkSummary,
    rules: Sequence[str],
    records: Sequence[EffectiveRecord],
    descendants: frozenset[str],
) -> int:
    """Return the index of the latest record matching `rules`, or `-1`."""
    cutoff = -1
    for idx, rec in enumerate(records):
        if any(_matches_invalidation(rule, rec, work, descendants) for rule in rules):
            cutoff = idx
    return cutoff


def _matches_invalidation(
    rule: str,
    record: EffectiveRecord,
    work: WorkSummary,
    descendants: frozenset[str],
) -> bool:
    """Tell whether `record` triggers one `invalidated_by` entry."""
    if rule.startswith(DESCENDANTS_ACTION_PREFIX):
        target = rule.removeprefix(DESCENDANTS_ACTION_PREFIX)
        return record.work in descendants and record.action == target
    if rule.startswith(DEPENDENCIES_ACTION_PREFIX):
        target = rule.removeprefix(DEPENDENCIES_ACTION_PREFIX)
        return record.work in work.depends_on and record.action == target
    return record.work == work.id and record.action == rule


def evaluate_action_evidence(
    work: WorkSummary,
    action_name: str,
    records: Sequence[EffectiveRecord],
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool = False,
) -> tuple[bool, tuple[EffectiveRecord, ...]]:
    """Evaluate one action's current run and return `(complete, evidence)`.

    Uses the action's pipeline, `invalidated_by` rules, on-demand cycle rule,
    and gate mode (`auto`). When the action is complete, `evidence` holds the
    exact effective stage records consumed to establish completion, in stage
    order (empty when every stage was bypassed).

    Args:
        work: Active Work summary with its resolved pipelines.
        action_name: Action name present in `work.pipelines`.
        records: Effective `Wio-*` records in oldest-to-newest order.
        config: Project configuration.
        descendants: Transitive descendant Work ids of `work`.
        auto: Whether unconfirmed `judge = "human"` gates are bypassed.

    Returns:
        `(True, evidence)` when the current run is complete, or `(False, ())`
        when incomplete or when an on-demand action has no current run.
    """
    stages = work.pipelines.get(action_name)
    if stages is None:
        return (False, ())
    fresh = _fresh_records(work, action_name, records, config, descendants)
    is_on_demand = (
        action_name in config.actions and config.actions[action_name].on_demand
    )
    if is_on_demand:
        action_records = _latest_cycle(fresh, stages)
        if not action_records:
            return (False, ())
    else:
        action_records = fresh
    return _collect_action_evidence(stages, action_records, config, auto=auto)


def _collect_action_evidence(
    stages: Sequence[str],
    action_records: Sequence[EffectiveRecord],
    config: Config,
    *,
    auto: bool = False,
) -> tuple[bool, tuple[EffectiveRecord, ...]]:
    """Walk `stages` against `action_records`, collecting consumed records."""
    cursor = 0
    evidence: list[EffectiveRecord] = []
    for idx in range(len(stages)):
        next_cursor, pending = _evaluate_stage(
            stages, idx, action_records, cursor, config, auto=auto
        )
        if pending is not None:
            return (False, ())
        if next_cursor > cursor:
            evidence.append(action_records[next_cursor - 1])
        cursor = next_cursor
    return (True, tuple(evidence))


def _evaluate_action(
    stages: Sequence[str],
    action_records: Sequence[EffectiveRecord],
    config: Config,
    *,
    auto: bool = False,
) -> tuple[str, str] | None:
    """Walk `stages` against `action_records`, returning `(stage, reason)` or `None`."""
    cursor = 0
    for idx in range(len(stages)):
        next_cursor, pending = _evaluate_stage(
            stages, idx, action_records, cursor, config, auto=auto
        )
        if pending is not None:
            return pending
        cursor = next_cursor
    return None


def _evaluate_stage(
    stages: Sequence[str],
    idx: int,
    action_records: Sequence[EffectiveRecord],
    cursor: int,
    config: Config,
    *,
    auto: bool = False,
) -> tuple[int, tuple[str, str] | None]:
    """Evaluate one stage at `idx`, returning `(next_cursor, pending)`."""
    stage_name = stages[idx]
    pos = _latest_stage_index(action_records, stage_name, cursor)
    stage_cfg = config.stages.get(stage_name)
    if stage_cfg is not None and stage_cfg.gate:
        pending = _check_gate(stages, idx, stage_cfg, action_records, pos, auto=auto)
        if pending is not None:
            return (cursor, pending)
        return (pos + 1 if pos is not None else cursor, None)
    if pos is None:
        return (cursor, (stage_name, f"Stage `{stage_name}` not yet recorded."))
    return (pos + 1, None)


def _latest_stage_index(
    action_records: Sequence[EffectiveRecord],
    stage_name: str,
    start: int,
) -> int | None:
    """Find the latest index `>= start` matching `stage_name`."""
    matches = [
        i
        for i in range(start, len(action_records))
        if action_records[i].stage == stage_name
    ]
    return matches[-1] if matches else None


def _check_gate(
    stages: Sequence[str],
    idx: int,
    stage_cfg: Stage,
    action_records: Sequence[EffectiveRecord],
    pos: int | None,
    *,
    auto: bool = False,
) -> tuple[str, str] | None:
    """Evaluate one gate stage, returning `(stage, reason)` when not yet passed."""
    stage_name = stages[idx]
    human_gate = stage_cfg.judge == "human"
    if pos is None:
        if auto and human_gate:
            return None
        return (stage_name, f"Gate `{stage_name}` awaiting review.")
    rec = action_records[pos]
    if rec.result != "pass":
        return _gate_back_edge(stages, idx, rec.result)
    if human_gate and rec.judge != "human" and not auto:
        return (stage_name, f"Gate `{stage_name}` requires human confirmation.")
    return None


def _gate_back_edge(
    stages: Sequence[str],
    idx: int,
    result: str | None,
) -> tuple[str, str]:
    """Return the back-edge stage and reason for a non-`pass` gate record."""
    stage_name = stages[idx]
    if idx > 0:
        prev = stages[idx - 1]
        return (prev, f"Gate `{stage_name}` reported `{result}`; redo `{prev}`.")
    return (
        stage_name,
        f"Gate `{stage_name}` reported `{result}`; retry `{stage_name}`.",
    )


@dataclass(frozen=True)
class _BlockerContext:
    """Shared read-only inputs for evaluating completion-ref blockers."""

    raw_by_id: Mapping[str, _RawWorkState]
    descendants_by_work: Mapping[str, frozenset[str]]
    config: Config
    snapshots: RevisionSnapshots | None
    auto: bool


def _build_next_step(
    raw: _RawWorkState,
    raw_by_id: Mapping[str, _RawWorkState],
    descendants_by_work: Mapping[str, frozenset[str]],
    config: Config,
    *,
    snapshots: RevisionSnapshots | None = None,
    auto: bool = False,
    getenv: Callable[[str], str | None] | None = None,
) -> NextStep:
    """Apply blocking rules and attach stage metadata to produce a `NextStep`.

    Args:
        raw: The Work's raw pipeline state.
        raw_by_id: Raw states for all active Works.
        descendants_by_work: Transitive descendants mapping.
        config: Project configuration.
        snapshots: Optional revision snapshots for completion-ref checks.
        auto: Whether unconfirmed human gates are bypassed.
        getenv: Optional environment lookup for per-harness stage resolution.

    Returns:
        The final `NextStep` for `raw.work`.
    """
    ctx = _BlockerContext(raw_by_id, descendants_by_work, config, snapshots, auto)
    if raw.done:
        return _build_done_step(raw, ctx)
    blockers = _blocking_ids(raw, raw_by_id, descendants_by_work, config)
    ref_blockers, scoped_ref_ids = _after_completion_blockers(raw, ctx)
    all_blocked_by = tuple(sorted({*blockers, *scoped_ref_ids}))
    gate, session, judge, next_metadata = _stage_metadata(raw.stage, config, getenv)
    status: WorkStatus = "blocked" if (all_blocked_by or ref_blockers) else "ready"
    reason = (
        _blocked_reason(all_blocked_by, ref_blockers)
        if status == "blocked"
        else raw.reason
    )
    action = (
        config.actions.get(raw.action)
        if status == "ready" and raw.action is not None
        else None
    )
    return NextStep(
        work_id=raw.work.id,
        title=raw.work.title,
        status=status,
        action=raw.action,
        stage=raw.stage,
        gate=gate,
        session=session,
        judge=judge,
        reason=reason,
        blocked_by=all_blocked_by,
        prolog=action.prolog if action is not None else None,
        completion_blockers=ref_blockers,
        next_metadata=next_metadata,
    )


def _build_done_step(raw: _RawWorkState, ctx: _BlockerContext) -> NextStep:
    """Build a `done` or publication-blocked `NextStep` for a locally complete Work."""
    ref_blockers = _terminal_completion_blockers(raw, ctx)
    status: WorkStatus = "blocked" if ref_blockers else "done"
    reason = _blocked_reason((), ref_blockers) if ref_blockers else raw.reason
    return NextStep(
        work_id=raw.work.id,
        title=raw.work.title,
        status=status,
        action=None,
        stage=None,
        gate=None,
        session=None,
        judge=None,
        reason=reason,
        blocked_by=(),
        completion_blockers=ref_blockers,
    )


def _terminal_completion_blockers(
    raw: _RawWorkState,
    ctx: _BlockerContext,
) -> tuple[CompletionBlocker, ...]:
    """Check completion refs on all locally completed actions of a done Work."""
    if ctx.snapshots is None:
        return ()
    found: list[CompletionBlocker] = []
    for action_name in sorted(raw.completed_actions):
        blocker = _check_completion_blocker(raw.work, action_name, ctx)
        if blocker is not None:
            found.append(blocker)
    return _sort_blockers(found)


def _after_completion_blockers(
    raw: _RawWorkState,
    ctx: _BlockerContext,
) -> tuple[tuple[CompletionBlocker, ...], set[str]]:
    """Collect completion-ref blockers and scoped Work ids for `raw.action`."""
    if (
        ctx.snapshots is None
        or raw.action is None
        or raw.action not in ctx.config.actions
    ):
        return ((), set())
    found: list[CompletionBlocker] = []
    scoped_ids: set[str] = set()
    for entry in ctx.config.actions[raw.action].after:
        entry_blockers, entry_ids = _entry_completion_blockers(entry, raw, ctx)
        found.extend(entry_blockers)
        scoped_ids.update(entry_ids)
    return (_sort_blockers(found), scoped_ids)


def _entry_completion_blockers(
    entry: str,
    raw: _RawWorkState,
    ctx: _BlockerContext,
) -> tuple[list[CompletionBlocker], set[str]]:
    """Evaluate completion-ref prerequisites for one `after` entry."""
    match parse_after_ref(entry):
        case SameWorkRef(target):
            blocker = _check_completion_blocker(raw.work, target, ctx)
            return ([blocker] if blocker is not None else [], set())
        case ScopedRef(scope="dependencies", action=target):
            return _scoped_completion_blockers(raw.work.depends_on, target, ctx)
        case ScopedRef(scope="descendants", action=target):
            desc = ctx.descendants_by_work.get(raw.work.id, frozenset())
            return _scoped_completion_blockers(desc, target, ctx)
        case _:
            return ([], set())


def _scoped_completion_blockers(
    work_ids: Iterable[str],
    target: str,
    ctx: _BlockerContext,
) -> tuple[list[CompletionBlocker], set[str]]:
    """Collect completion blockers across `work_ids` for `target` action."""
    found: list[CompletionBlocker] = []
    blocking_ids: set[str] = set()
    for wid in work_ids:
        if wid not in ctx.raw_by_id:
            continue
        blocker = _check_completion_blocker(ctx.raw_by_id[wid].work, target, ctx)
        if blocker is not None:
            found.append(blocker)
            blocking_ids.add(wid)
    return (found, blocking_ids)


def _check_completion_blocker(
    work: WorkSummary,
    action_name: str,
    ctx: _BlockerContext,
) -> CompletionBlocker | None:
    """Return a `CompletionBlocker` when `(work, action_name)` has not landed."""
    if ctx.snapshots is None or action_name not in work.pipelines:
        return None
    action_cfg = ctx.config.actions.get(action_name)
    if action_cfg is None or action_cfg.completion_ref is None:
        return None
    from wio.next.completion import evaluate_action_completion

    result = evaluate_action_completion(
        work,
        action_name,
        ctx.snapshots,
        ctx.config,
        ctx.descendants_by_work.get(work.id, frozenset()),
        auto=ctx.auto,
    )
    if result.outcome == "landed":
        return None
    return CompletionBlocker(
        work_id=result.work_id,
        action=result.action,
        ref=result.ref,
        reason=result.outcome,
    )


def _sort_blockers(
    blockers: Sequence[CompletionBlocker],
) -> tuple[CompletionBlocker, ...]:
    """Deduplicate and sort completion blockers by `(work_id, action, ref)`."""
    unique = {(b.work_id, b.action, b.ref): b for b in blockers}
    return tuple(unique[key] for key in sorted(unique))


def _blocked_reason(
    blocked_by: tuple[str, ...],
    ref_blockers: tuple[CompletionBlocker, ...],
) -> str:
    """Build a concise human-readable reason for a blocked Work."""
    if ref_blockers:
        first = ref_blockers[0]
        return (
            f"Waiting for `{first.work_id}` action `{first.action}` to land on "
            f"`{first.ref}` ({first.reason})."
        )
    return f"Blocked by {', '.join(blocked_by)}."


def _action_complete(state: _RawWorkState, action_name: str) -> bool:
    """Tell whether `action_name` has passed (or is absent) on `state.work`."""
    return (
        action_name not in state.work.pipelines
        or action_name in state.completed_actions
    )


def _incomplete_targets(
    ids: Iterable[str],
    target: str,
    raw_by_id: Mapping[str, _RawWorkState],
) -> set[str]:
    """Return active Work ids in `ids` that have not completed `target`."""
    return {
        wid
        for wid in ids
        if wid in raw_by_id and not _action_complete(raw_by_id[wid], target)
    }


def _scoped_blockers(
    entry: str,
    raw: _RawWorkState,
    raw_by_id: Mapping[str, _RawWorkState],
    descendants_by_work: Mapping[str, frozenset[str]],
) -> set[str]:
    """Return blocking Work ids for one scoped `after` entry."""
    match parse_after_ref(entry):
        case ScopedRef(scope="dependencies", action=target):
            return _incomplete_targets(raw.work.depends_on, target, raw_by_id)
        case ScopedRef(scope="descendants", action=target):
            descendants = descendants_by_work.get(raw.work.id, frozenset())
            return _incomplete_targets(descendants, target, raw_by_id)
        case _:
            return set()


def _blocking_ids(
    raw: _RawWorkState,
    raw_by_id: Mapping[str, _RawWorkState],
    descendants_by_work: Mapping[str, frozenset[str]],
    config: Config,
) -> tuple[str, ...]:
    """Return sorted Work ids blocking `raw.work`'s proposed action."""
    if raw.action is None or raw.action not in config.actions:
        return ()
    blockers: set[str] = set()
    for entry in config.actions[raw.action].after:
        blockers.update(_scoped_blockers(entry, raw, raw_by_id, descendants_by_work))
    return tuple(sorted(blockers))


def _absent_env(_name: str) -> None:
    """Return `None` when no environment lookup was supplied."""
    return


def _stage_metadata(
    stage_name: str | None,
    config: Config,
    getenv: Callable[[str], str | None] | None = None,
) -> tuple[
    bool | None,
    SessionMode | None,
    Judge | None,
    str | None,
]:
    """Resolve `(gate, session, judge, next_metadata)` for `stage_name`."""
    if stage_name is None:
        return (None, None, None, None)
    stage_cfg = config.stages.get(stage_name)
    if stage_cfg is None:
        return (False, "any", None, None)
    judge: Judge | None = (
        ("human" if stage_cfg.judge == "human" else "agent") if stage_cfg.gate else None
    )
    resolved = resolve_stage_settings(
        stage_cfg,
        config.harnesses,
        config.prefer_harness,
        getenv if getenv is not None else _absent_env,
    )
    return (stage_cfg.gate, resolved.session, judge, resolved.next_metadata)
