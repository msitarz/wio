# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for reading effective `Wio-*` records from git history."""

from collections.abc import Sequence
from dataclasses import dataclass

from wio.io.ports import History
from wio.models.commits import Commit
from wio.models.config import Reader

@dataclass(frozen=True)
class EffectiveRecord:
    """One effective `Wio-*` record from a non-reverted commit.

    Guarantees:
        - Immutable value object.
        - `pipeline` holds the ordered tuple of stage names parsed from a
          valid `Wio-Pipeline` trailer, or `None` when `Wio-Pipeline` is
          absent from the record.
    """

    commit: str
    work: str
    action: str
    stage: str
    result: str | None
    judge: str | None
    position: int = 0
    pipeline: tuple[str, ...] | None = None

def effective_records_from_commits(
    commits: Sequence[Commit],
    reader: Reader,
) -> tuple[EffectiveRecord, ...]:
    """Derive effective `Wio-*` records from newest-first commits, oldest first.

    Guarantees:
        - Drops reverted commits while honoring revert-of-revert.
        - Parses valid `Wio-Pipeline` values into `EffectiveRecord.pipeline`
          and sets `pipeline=None` when omitted.
        - Skips commits without records, `Wio-Work: none`, and malformed
          records (including records carrying a syntactically malformed
          `Wio-Pipeline`).
        - Preserves oldest-to-newest commit order and in-commit record order.
        - Pure and deterministic.

    Args:
        commits: First-parent commits in newest-first order.
        reader: Configured `trailers.reader` (`"scan"` or `"git"`).

    Returns:
        Effective records in oldest-to-newest order.
    """
    ...

def read_effective_records(
    history: History,
    reader: Reader,
    revision: str = "HEAD",
) -> tuple[EffectiveRecord, ...]:
    """Read effective `Wio-*` records from first-parent history, oldest first.

    Guarantees:
        - Walks `history.first_parents(revision)` once and delegates parsing
          and revert settlement to `effective_records_from_commits`.

    Args:
        history: Read-only git history port.
        reader: Configured `trailers.reader` (`"scan"` or `"git"`).
        revision: Git revision to walk along first parents.

    Returns:
        Effective records in oldest-to-newest order.
    """
    ...
