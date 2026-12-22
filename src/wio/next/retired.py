# SPDX-License-Identifier: Apache-2.0
"""Verify retired-Work action delivery from git history for `wio contracts check`."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from wio.io.ports import History
    from wio.models.config import Config
    from wio.models.retired import RetiredOutcome
    from wio.next.completion import RevisionSnapshots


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
        msg = f"RetiredDeliveryChecker.check_action({work_id}, {action}, {config})"
        raise NotImplementedError(msg)
