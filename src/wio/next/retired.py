# SPDX-License-Identifier: Apache-2.0
"""Verify retired-Work action delivery from git history for `wio contracts check`."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from wio.models.frozen import freeze
from wio.models.retired import (
    AwaitingRef,
    NoRecords,
    RefUnavailable,
    Satisfied,
    Unsatisfied,
)
from wio.next.completion import RevisionSnapshots, evaluate_action_completion
from wio.next.state import WorkSummary, evaluate_action_evidence, fresh_action_records

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.io.ports import History
    from wio.models.config import Config
    from wio.models.retired import RetiredOutcome
    from wio.next.history import EffectiveRecord


@dataclass
class RetiredDeliveryChecker:
    """Verify whether a retired Work completed a required action in git history.

    Satisfies `wio.contracts.ports.RetiredDeliveryChecker` structurally using
    `wio.next` history, state, and completion-ref semantics. Read-only and
    caches `HEAD` and each distinct `completion_ref` snapshot once per instance.
    """

    history: History
    _snapshots: RevisionSnapshots | None = field(default=None, init=False, repr=False)

    def check_action(
        self,
        work_id: str,
        action: str,
        config: Config,
    ) -> RetiredOutcome:
        """Verify whether `work_id` completed `action` under its recorded pipeline.

        Args:
            work_id: The absent `depends_on` Work id to verify.
            action: The required dependency action name.
            config: Loaded project configuration.

        Returns:
            The `RetiredOutcome` variant for `(work_id, action)`.
        """
        snapshots = self._get_snapshots(config)
        head = snapshots.head()
        if not any(record.work == work_id for record in head):
            return NoRecords()
        stages = _resolve_recorded_pipeline(work_id, action, head, config)
        if stages is None:
            return Unsatisfied()
        summary = WorkSummary(work_id, None, None, (), freeze({action: stages}))
        action_cfg = config.actions.get(action)
        if action_cfg is not None and action_cfg.completion_ref is not None:
            return _check_with_ref(summary, action, snapshots, config)
        return _check_head_only(summary, action, head, config)

    def _get_snapshots(self, config: Config) -> RevisionSnapshots:
        """Return the single per-invocation `RevisionSnapshots` cache."""
        if self._snapshots is None:
            self._snapshots = RevisionSnapshots(self.history, config.trailers.reader)
        return self._snapshots


def _resolve_recorded_pipeline(
    work_id: str,
    action: str,
    head: Sequence[EffectiveRecord],
    config: Config,
) -> tuple[str, ...] | None:
    """Resolve the recorded pipeline from the latest fresh record."""
    fresh = fresh_action_records(work_id, action, head, config)
    if not fresh:
        return None
    pipeline = fresh[-1].pipeline
    if not pipeline or any(stage not in config.stages for stage in pipeline):
        return None
    return pipeline


def _check_head_only(
    summary: WorkSummary,
    action: str,
    head: Sequence[EffectiveRecord],
    config: Config,
) -> RetiredOutcome:
    """Check one recorded pipeline against `HEAD` effective records only."""
    complete, evidence = evaluate_action_evidence(
        summary, action, head, config, frozenset(), auto=True
    )
    return Satisfied() if complete and evidence else Unsatisfied()


def _check_with_ref(
    summary: WorkSummary,
    action: str,
    snapshots: RevisionSnapshots,
    config: Config,
) -> RetiredOutcome:
    """Check one recorded pipeline against `HEAD` and configured `completion_ref`."""
    result = evaluate_action_completion(
        summary, action, snapshots, config, frozenset(), auto=True
    )
    match result.outcome:
        case "landed":
            return Satisfied()
        case "awaiting_ref":
            return AwaitingRef(result.ref)
        case "ref_unavailable":
            return RefUnavailable(result.ref)
        case _:
            return Unsatisfied()
