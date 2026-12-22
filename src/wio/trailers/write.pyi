# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for the write form of `wio trailers` and review checking."""

from argparse import ArgumentParser, Namespace
from collections.abc import Sequence
from dataclasses import dataclass

from wio.io.ports import Stdio
from wio.models.reviews import Accepted, Refusal
from wio.trailers import Services

@dataclass(frozen=True)
class TrailersReviewChecker:
    """Review checker backed by the `wio.trailers` service ports.

    Guarantees:
        - Checks review arguments against the same record syntax, contract,
          and gate rules as `run_write` without writing an event or printing
          a record.
        - Attaches the Work's resolved `Wio-Pipeline` internally from
          `services.contracts.pipeline(work, action)` before calling
          `validate_record`, so callers such as `wio log review` require no
          pipeline argument.
    """

    services: Services

    def check(
        self,
        work: str,
        action: str,
        stage: str,
        result: str,
        judge: str,
        cites: Sequence[str],
    ) -> Accepted | Refusal:
        """Check a review without writing an event or printing a record.

        Guarantees:
            - Refuses comma-separated multi-Work ids via `TrailersError`.
            - Attaches `Wio-Pipeline` internally when the Work declares
              `action`, returning `Accepted` for valid gate reviews without
              failing on missing `Wio-Pipeline`.

        Args:
            work: The Work id under review.
            action: The action containing the gate stage.
            stage: The reviewed gate stage name.
            result: Overall gate result.
            judge: Gate judge (`"human"` or `"agent"`).
            cites: Review citations in original order.

        Returns:
            `Accepted` with the checked event and warnings, or `Refusal`.
        """
        ...

def configure_write(parser: ArgumentParser) -> None:
    """Configure the write-form arguments on `parser`.

    Guarantees:
        - Registers only the positional `work`, `action`, `stage` arguments
          and `--items`, `--result`, `--judge`, `--cite` options (no manual
          pipeline CLI flag).
        - Performs no I/O.

    Args:
        parser: Subparser created for the write form.
    """
    ...

def run_write(services: Services, args: Namespace, stdio: Stdio) -> int:
    """Print a checked `Wio-*` record and log any review event.

    Guarantees:
        - Automatically resolves `services.contracts.pipeline(work, action)`
          (expanding presets, templates, defaults, and per-contract overrides)
          and emits `Wio-Pipeline` immediately after `Wio-Action` when the
          Work declares `action`.
        - Omits `Wio-Pipeline`, emits the missing-action warning on stderr,
          prints the remaining record on stdout, and exits `0` when the Work
          does not declare `action` (while action and stage exist in config).
        - Prints nothing to stdout and exits `1` on any validation error.

    Args:
        services: Ports for config, contracts, rules, history, and events.
        args: Arguments parsed by `configure_write`.
        stdio: Standard output and error streams.

    Returns:
        `0` when a record is printed, or `1` when refused.

    Raises:
        TrailersError: If `args.work` names a comma-separated list of Works.
        ConfigurationError: If project configuration cannot be loaded.
    """
    ...
