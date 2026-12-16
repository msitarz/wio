# SPDX-License-Identifier: Apache-2.0
"""The `wio next` CLI command handler."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from wio.env import auto_mode
from wio.errors import WioError
from wio.next.completion import RevisionSnapshots
from wio.next.render import render_step, render_steps
from wio.next.state import evaluate_next

if TYPE_CHECKING:
    from argparse import Namespace
    from collections.abc import Sequence

    from wio.env.ports import Environment
    from wio.io.ports import History, Stdio
    from wio.next.state import NextStep, WorkSummary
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
        environment: Optional environment port for `WIO_AUTO` validation.
    """

    settings: Settings
    history: History
    works: WorkSource
    environment: Environment | None = None

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Print ready Works and available handoffs, or one requested Work.

        Args:
            args: Parsed arguments carrying `work` (`str | None`) and `json`
                (`bool`).
            stdio: Standard streams to write output to.

        Returns:
            Exit code `0` on success.

        Raises:
            WioError: If `args.work` names an unknown Work id, or if
                `WIO_AUTO` is set to an invalid value.
        """
        auto = auto_mode(self.environment) if self.environment is not None else False
        config = self.settings.load()
        snapshots = RevisionSnapshots(self.history, config.trailers.reader)
        records = snapshots.head()
        getenv = self.environment.get if self.environment is not None else None
        steps = evaluate_next(
            self.works.load(),
            records,
            config,
            auto=auto,
            snapshots=snapshots,
            getenv=getenv,
        )
        work_id: str | None = args.work
        as_json: bool = args.json
        if work_id is None:
            stdio.stdout.write(render_steps(_visible_steps(steps), as_json=as_json))
            return 0
        by_id = {step.work_id: step for step in steps}
        if work_id not in by_id:
            msg = f"Unknown Work `{work_id}`."
            raise WioError(msg)
        stdio.stdout.write(render_step(by_id[work_id], as_json=as_json))
        return 0


def _visible_steps(steps: Sequence[NextStep]) -> tuple[NextStep, ...]:
    """Collect ready Works and Works with publication blockers or available handoffs."""
    return tuple(step for step in steps if _is_aggregate_visible(step))


def _is_aggregate_visible(step: NextStep) -> bool:
    """Tell whether `step` appears in aggregate `wio next` output."""
    return (
        step.status == "ready"
        or bool(step.completion_blockers)
        or any(epilog.available for epilog in step.epilogs)
    )
