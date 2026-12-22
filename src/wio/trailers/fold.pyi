# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for folding commit-range `Wio-*` records into PR blocks."""

from argparse import ArgumentParser, Namespace
from collections.abc import Sequence
from dataclasses import dataclass

from wio.io.ports import Stdio
from wio.models.commits import Commit
from wio.models.config import Reader
from wio.trailers import Services

@dataclass(frozen=True)
class FoldedRecord:
    """One folded record for a single Work or a list of Works sharing fields.

    Guarantees:
        - Immutable value object.
        - `pipeline` stores the ordered tuple of stage names parsed from
          `Wio-Pipeline`, or `None` for legacy records lacking `Wio-Pipeline`.
    """

    works: tuple[str, ...]
    action: str
    stage: str
    items: tuple[str, ...]
    result: str | None
    judge: str | None
    pipeline: tuple[str, ...] | None = None

@dataclass(frozen=True)
class Folded:
    """Result of folding a commit range's reverts and `Wio-*` records.

    Attributes:
        reverts: Reverted commit ids outside the range, in history order.
        records: Folded records in history order.
    """

    reverts: tuple[str, ...]
    records: tuple[FoldedRecord, ...]

def fold_commits(commits: Sequence[Commit], reader: Reader) -> Folded:
    """Settle reverts and fold `Wio-*` records across a range of commits.

    Guarantees:
        - Parses `Wio-Pipeline` onto each expanded `FoldedRecord.pipeline`
          (or `None` when absent).
        - When merging consecutive records for the same `(works, action,
          stage)`, keeps `later.pipeline` if non-`None`, otherwise
          `earlier.pipeline`.
        - When merging adjacent records across Works that share action, stage,
          items, result, and judge, merges them only when their `pipeline`
          tuples are equal (`None` matches only `None`); differing pipelines
          stay separate folded records.
        - Pure and deterministic.

    Args:
        commits: Commits of the revision range in oldest-first order.
        reader: Configured `trailers.reader` (`"scan"` or `"git"`).

    Returns:
        The settled `Folded` reverts and records.
    """
    ...

def render_block(folded: Folded) -> str:
    """Render folded reverts and records as trailing pull-request paragraphs.

    Guarantees:
        - Emits `Wio-Pipeline` immediately after `Wio-Action` for every folded
          record whose `pipeline` is non-`None`, and omits `Wio-Pipeline` when
          `pipeline` is `None`.
        - Separates paragraphs by one blank line and returns `""` when empty.

    Args:
        folded: Folded reverts and records.

    Returns:
        Rendered trailer block text.
    """
    ...

def fold_body(body: str, folded: Folded) -> str | None:
    """Replace trailing folded paragraphs at the end of a pull request body.

    Guarantees:
        - Preserves prose verbatim and returns `None` when `body` already ends
          with `render_block(folded)`.

    Args:
        body: Existing pull request body text.
        folded: Folded reverts and records to place at the end.

    Returns:
        Updated body text, or `None` when unchanged.
    """
    ...

def configure_fold(parser: ArgumentParser) -> None:
    """Register the `block` and `body` subcommands on `parser`.

    Guarantees:
        - Performs no I/O.

    Args:
        parser: Subparser created for `wio trailers fold`.
    """
    ...

def run_fold(services: Services, args: Namespace, stdio: Stdio) -> int:
    """Execute `wio trailers fold block|body <range>`.

    Guarantees:
        - Resolves commits through `services.history`, folds them with
          `fold_commits`, and writes rendered output to `stdio.stdout`.

    Args:
        services: Ports providing settings and git history.
        args: Arguments parsed by `configure_fold`.
        stdio: Standard input and output streams.

    Returns:
        `0` on success.

    Raises:
        TrailersError: If the revision range cannot be resolved.
        ConfigurationError: If project configuration cannot be loaded.
    """
    ...
