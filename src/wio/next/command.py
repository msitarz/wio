# SPDX-License-Identifier: Apache-2.0
"""The `wio next` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from argparse import Namespace
    from collections.abc import Sequence

    from wio.io.ports import History, Stdio
    from wio.next.state import WorkSummary
    from wio.ports import Settings


class WorkSource(Protocol):
    """Read-only port supplying active Works with resolved pipelines."""

    def load(self) -> Sequence[WorkSummary]:
        """Load all active Works with their resolved action pipelines.

        Returns:
            Active `WorkSummary` items in any order.
        """
        ...


@dataclass(frozen=True)
class NextCommand:
    """Run `wio next [<work>] [--json]` read-only from git history and contracts.

    Attributes:
        settings: Read-only project settings port.
        history: Read-only git history port.
        works: Read-only active Works port.
    """

    settings: Settings
    history: History
    works: WorkSource

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Evaluate and print ready Works or one requested Work's status.

        Args:
            args: Parsed arguments carrying `work` (`str | None`) and `json`
                (`bool`).
            stdio: Standard streams to write output to.

        Returns:
            Exit code `0` on success.

        Raises:
            WioError: If `args.work` names an unknown Work id.
        """
        del args, stdio
        raise NotImplementedError
