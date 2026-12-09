# SPDX-License-Identifier: Apache-2.0
"""Algebraic data type for retired-dependency verification outcomes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Satisfied:
    """The retired Work satisfied the required action with non-empty evidence.

    At `HEAD`, at least one current candidate pipeline completed with non-empty
    effective stage records (bypassing unconfirmed or agent-passed human gates).
    When the action configures `completion_ref`, the same `(commit, position)`
    evidence also landed on that ref.
    """


@dataclass(frozen=True)
class NoRecords:
    """`HEAD` holds no non-reverted `Wio-*` records for the dependency id.

    Covers unknown ids, unborn `HEAD` repositories with no commits, and ids
    whose only `Wio-*` commits were reverted.
    """


@dataclass(frozen=True)
class Unsatisfied:
    """`HEAD` holds non-reverted records that satisfy no current pipeline.

    Covers partial deliveries, invalidated runs, explicit non-`pass` gate
    records, unpassed agent-judged gates, zero-record human-gate-only
    completions, and records written under an older action name or superseded
    pipeline.
    """


@dataclass(frozen=True)
class AwaitingRef:
    """The action completed at `HEAD` but has not landed on `completion_ref`.

    Attributes:
        ref: Exact configured `completion_ref` that lacks matching landed
            completion evidence (absent, older, pre-squash mismatch, or
            reverted on `ref`).
    """

    ref: str


@dataclass(frozen=True)
class RefUnavailable:
    """The action completed at `HEAD` but `completion_ref` cannot be read.

    Attributes:
        ref: Exact configured `completion_ref` that is missing or unreadable
            in the local repository.
    """

    ref: str


type RetiredOutcome = Satisfied | NoRecords | Unsatisfied | AwaitingRef | RefUnavailable
"""Result of verifying one `(work_id, action)` retired dependency."""
