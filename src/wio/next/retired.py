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
from wio.next.state import WorkSummary, evaluate_action_evidence

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.io.ports import History
    from wio.models.config import Config
    from wio.models.retired import RetiredOutcome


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
        pipelines: Sequence[tuple[str, ...]],
        config: Config,
    ) -> RetiredOutcome:
        """Verify whether `work_id` completed `action` under any candidate pipeline.

        Args:
            work_id: The absent `depends_on` Work id to verify.
            action: The required dependency action name.
            pipelines: Candidate resolved stage tuples.
            config: Loaded project configuration.

        Returns:
            The `RetiredOutcome` variant for `(work_id, action)`.
        """
        snapshots = self._get_snapshots(config)
        head = snapshots.head()
        if not any(record.work == work_id for record in head):
            return NoRecords()
        action_cfg = config.actions.get(action)
        if action_cfg is not None and action_cfg.completion_ref is not None:
            return self._check_with_ref(work_id, action, pipelines, snapshots, config)
        return self._check_head_only(work_id, action, pipelines, snapshots, config)

    def _get_snapshots(self, config: Config) -> RevisionSnapshots:
        """Return the single per-invocation `RevisionSnapshots` cache."""
        if self._snapshots is None:
            self._snapshots = RevisionSnapshots(self.history, config.trailers.reader)
        return self._snapshots

    def _check_head_only(
        self,
        work_id: str,
        action: str,
        pipelines: Sequence[tuple[str, ...]],
        snapshots: RevisionSnapshots,
        config: Config,
    ) -> RetiredOutcome:
        """Check candidate pipelines against `HEAD` effective records only."""
        head = snapshots.head()
        for stages in pipelines:
            summary = WorkSummary(work_id, None, None, (), freeze({action: stages}))
            complete, evidence = evaluate_action_evidence(
                summary, action, head, config, frozenset(), auto=True
            )
            if complete and evidence:
                return Satisfied()
        return Unsatisfied()

    def _check_with_ref(
        self,
        work_id: str,
        action: str,
        pipelines: Sequence[tuple[str, ...]],
        snapshots: RevisionSnapshots,
        config: Config,
    ) -> RetiredOutcome:
        """Check candidate pipelines against `HEAD` and configured `completion_ref`."""
        best: RetiredOutcome = Unsatisfied()
        for stages in pipelines:
            summary = WorkSummary(work_id, None, None, (), freeze({action: stages}))
            result = evaluate_action_completion(
                summary, action, snapshots, config, frozenset(), auto=True
            )
            match result.outcome:
                case "landed":
                    return Satisfied()
                case "awaiting_ref":
                    best = AwaitingRef(result.ref)
                case "ref_unavailable" if isinstance(best, Unsatisfied):
                    best = RefUnavailable(result.ref)
                case _:
                    pass
        return best
