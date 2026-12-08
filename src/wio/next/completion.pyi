# SPDX-License-Identifier: Apache-2.0
"""Verify whether a locally complete action has landed on its completion ref."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from wio.io.ports import History
from wio.models.config import Config, Reader
from wio.next.history import EffectiveRecord
from wio.next.state import WorkSummary

type CompletionOutcome = Literal[
    "local_incomplete",
    "no_stage_records",
    "ref_unavailable",
    "awaiting_ref",
    "landed",
]
"""Result of comparing an action's current run at `HEAD` and its completion ref."""

@dataclass(frozen=True)
class ActionCompletion:
    """Landing verification result for one `(work, action)` with a completion ref.

    Attributes:
        work_id: The 6-character Work id.
        action: The evaluated action name.
        ref: The exact configured `completion_ref`.
        outcome: First matching landing outcome from the contract table.
        local_complete: Whether the action's current run is complete at `HEAD`.
    """

    work_id: str
    action: str
    ref: str
    outcome: CompletionOutcome
    local_complete: bool

class RevisionSnapshots:
    """Per-invocation cache of resolved commits and effective records per revision.

    Resolves each ref name to a commit at most once per invocation and reads
    its first-parent effective records from that single snapshot.
    """

    def __init__(
        self,
        history: History,
        reader: Reader,
        *,
        head_records: Sequence[EffectiveRecord] | None = None,
    ) -> None:
        """Create a snapshot cache backed by `history` and `reader`.

        Args:
            history: Read-only git history port.
            reader: Configured `trailers.reader` (`"scan"` or `"git"`).
            head_records: Optional pre-read effective records for `HEAD`.
        """
        ...

    def head(self) -> tuple[EffectiveRecord, ...]:
        """Return the cached effective records for `HEAD`."""
        ...

    def ref(self, ref: str) -> tuple[EffectiveRecord, ...] | None:
        """Return the cached effective records for `ref`, or `None` if unreadable.

        Resolves `ref` locally via `History.rev_parse` and walks first-parent
        history from that commit once per invocation. Returns `None` when `ref`
        cannot be resolved or read.

        Args:
            ref: Exact fully qualified git ref name under `refs/`.

        Returns:
            Effective records for `ref` in oldest-to-newest order, or `None`
            when `ref` is unavailable.
        """
        ...

def evaluate_action_completion(
    work: WorkSummary,
    action_name: str,
    snapshots: RevisionSnapshots,
    config: Config,
    descendants: frozenset[str],
    *,
    auto: bool = False,
) -> ActionCompletion:
    """Verify whether `work`'s `action_name` has landed on its configured ref.

    Compares the effective stage records that establish completion at `HEAD`
    and at `config.actions[action_name].completion_ref` by git commit and
    position within that commit. Short-circuits before reading the ref when
    the outcome is `local_incomplete` or `no_stage_records`.

    Args:
        work: Active Work summary with its resolved pipelines.
        action_name: Name of an action on `work` with a configured `completion_ref`.
        snapshots: Per-invocation revision snapshot cache.
        config: Project configuration.
        descendants: Transitive descendant Work ids of `work`.
        auto: Whether unconfirmed `judge = "human"` gates are bypassed.

    Returns:
        The `ActionCompletion` outcome and local completion flag.
    """
    ...
