# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for retired-Work delivery verification in `wio.next`."""

from dataclasses import dataclass

from wio.io.ports import History
from wio.models.config import Config
from wio.models.retired import RetiredOutcome

@dataclass
class RetiredDeliveryChecker:
    """Verify whether a retired Work completed a required action in git history.

    Guarantees:
        - Satisfies `wio.contracts.ports.RetiredDeliveryChecker` structurally
          without importing `wio.contracts`.
        - Read-only: performs no writes to the working tree, git repository,
          or event log.
        - Invokes `History.first_parents("HEAD")` at most once and
          `History.rev_parse` + `History.first_parents` at most once per
          distinct `completion_ref` per instance, with zero `History.list_files`
          or `History.show` calls.
    """

    history: History

    def check_action(
        self,
        work_id: str,
        action: str,
        config: Config,
    ) -> RetiredOutcome:
        """Verify whether `work_id` completed `action` under its recorded pipeline.

        Guarantees:
            - Returns `NoRecords()` when `HEAD` has no non-reverted effective
              records for `work_id` (including unborn `HEAD` or when all
              commits for `work_id` were reverted or skipped as malformed).
            - Resolves the exact pipeline solely from `EffectiveRecord.pipeline`
              on the latest fresh (post-`invalidated_by` cutoff) effective
              record for `(work_id, action)`, with no candidate-template
              fallback.
            - Returns `Unsatisfied()` when no fresh record for `(work_id,
              action)` exists, when its `pipeline` is `None`, or when any stage
              in its recorded pipeline is absent from `config.stages`.
            - Evaluates that single exact pipeline via `evaluate_action_evidence`
              (and `evaluate_action_completion` when `completion_ref` is
              configured) with human-gate bypass enabled regardless of
              `WIO_AUTO`, enforcing agent gates, explicit non-`pass` gate
              records, reverts, `invalidated_by` cutoffs, and non-empty stage
              evidence.

        Args:
            work_id: The absent `depends_on` Work id to verify.
            action: The required dependency action name.
            config: Loaded project configuration.

        Returns:
            The `RetiredOutcome` variant for `(work_id, action)`.
        """
        ...
