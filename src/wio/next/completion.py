# SPDX-License-Identifier: Apache-2.0
"""Verify whether a locally complete action has landed on its completion ref."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from wio.next.history import (
    EffectiveRecord,
    effective_records_from_commits,
    read_effective_records,
)
from wio.next.state import WorkSummary, evaluate_action_evidence

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.io.ports import History
    from wio.models.config import Config, Reader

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
        self._history = history
        self._reader = reader
        self._head: tuple[EffectiveRecord, ...] | None = (
            tuple(head_records) if head_records is not None else None
        )
        self._by_ref: dict[str, tuple[EffectiveRecord, ...] | None] = {}
        self._by_commit: dict[str, tuple[EffectiveRecord, ...]] = {}

    def head(self) -> tuple[EffectiveRecord, ...]:
        """Return the cached effective records for `HEAD`.

        Also indexes the snapshot under `HEAD`'s tip commit SHA so a later
        `ref()` resolving to the same commit reuses it without re-walking
        first-parent history.
        """
        if self._head is None:
            commits = self._history.first_parents("HEAD")
            records = effective_records_from_commits(commits, self._reader)
            self._head = records
            if commits:
                self._by_commit[commits[0].id] = records
        return self._head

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
        if ref in self._by_ref:
            return self._by_ref[ref]
        records = self._load_ref(ref)
        self._by_ref[ref] = records
        return records

    def _load_ref(self, ref: str) -> tuple[EffectiveRecord, ...] | None:
        """Resolve `ref` to a commit and read its first-parent records."""
        try:
            commit_id = self._history.rev_parse(ref)
        except ValueError:
            return None
        if commit_id in self._by_commit:
            return self._by_commit[commit_id]
        try:
            records = read_effective_records(self._history, self._reader, commit_id)
        except ValueError:
            return None
        self._by_commit[commit_id] = records
        return records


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

    Raises:
        ValueError: If `action_name` has no configured `completion_ref`.
    """
    action_cfg = config.actions.get(action_name)
    if action_cfg is None or action_cfg.completion_ref is None:
        msg = f"Action `{action_name}` has no configured completion_ref."
        raise ValueError(msg)
    ref = action_cfg.completion_ref
    head_complete, head_evidence = evaluate_action_evidence(
        work, action_name, snapshots.head(), config, descendants, auto=auto
    )
    if not head_complete:
        return ActionCompletion(
            work.id, action_name, ref, "local_incomplete", local_complete=False
        )
    if not head_evidence:
        return ActionCompletion(
            work.id, action_name, ref, "no_stage_records", local_complete=True
        )
    ref_records = snapshots.ref(ref)
    if ref_records is None:
        return ActionCompletion(
            work.id, action_name, ref, "ref_unavailable", local_complete=True
        )
    ref_complete, ref_evidence = evaluate_action_evidence(
        work, action_name, ref_records, config, descendants, auto=auto
    )
    outcome: CompletionOutcome = (
        "landed"
        if ref_complete and _evidence_key(head_evidence) == _evidence_key(ref_evidence)
        else "awaiting_ref"
    )
    return ActionCompletion(work.id, action_name, ref, outcome, local_complete=True)


def _evidence_key(
    evidence: Sequence[EffectiveRecord],
) -> tuple[tuple[str, int], ...]:
    """Extract `(commit, position)` pairs identifying each consumed record."""
    return tuple((record.commit, record.position) for record in evidence)
