# SPDX-License-Identifier: Apache-2.0
"""Shared harness detection, thresholds, and delivery target resolution."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from argparse import ArgumentParser
    from collections.abc import Callable

    from wio.models.config import Bundle, Log

DEFAULT_SIZE_THRESHOLD: int = 4096
"""Fallback UTF-8 byte threshold (`4096`) for harness auto-delivery when unset."""


@dataclass(frozen=True)
class DeliveryThresholds:
    """Resolved harness detection and byte thresholds for output delivery.

    Attributes:
        harness_detected: Whether any configured harness session variable is set.
        auto_threshold: Byte limit triggering automatic temporary-file delivery.
        explicit_threshold: Configured byte limit for inline size warnings, or `None`.
    """

    harness_detected: bool
    auto_threshold: int
    explicit_threshold: int | None


@dataclass(frozen=True)
class InlineTarget:
    """Delivery variant writing rendered output directly to standard output."""


@dataclass(frozen=True)
class TempFileTarget:
    """Delivery variant writing rendered output to a default temporary file."""


@dataclass(frozen=True)
class ExplicitFileTarget:
    """Delivery variant writing rendered output to a caller-supplied path.

    Attributes:
        path: Caller-supplied destination path preserved verbatim.
    """

    path: str


type DeliveryTarget = InlineTarget | TempFileTarget | ExplicitFileTarget
"""Algebraic data type for the resolved output delivery destination."""


def _matched_harnesses(
    log: Log, getenv: Callable[[str], str | None]
) -> tuple[str, ...]:
    """Return harness names in config order with a present session variable."""
    return tuple(
        name
        for name, harness in log.harnesses.items()
        if any(getenv(variable) is not None for variable in harness.session)
    )


def _resolve_matched_thresholds(
    _matches: tuple[str, ...],
    bundle: Bundle,
    _log: Log,
    _getenv: Callable[[str], str | None],
) -> DeliveryThresholds:
    """Resolve thresholds for one or more matched harnesses.

    Wiring stub: preserves global fallback thresholds until implementation
    wires per-harness overrides, preference resolution, and ambiguous minimums.
    """
    explicit = bundle.size_threshold
    auto = explicit if explicit is not None else DEFAULT_SIZE_THRESHOLD
    return DeliveryThresholds(
        harness_detected=True,
        auto_threshold=auto,
        explicit_threshold=explicit,
    )


def resolve_delivery_thresholds(
    bundle: Bundle,
    log: Log,
    getenv: Callable[[str], str | None],
) -> DeliveryThresholds:
    """Resolve harness presence and effective delivery thresholds from config and env.

    Matches `wio.log.identify` presence semantics without emitting warnings or
    writing log events.

    Args:
        bundle: Effective bundle settings, including optional global and
            per-harness `size_threshold` overrides.
        log: Effective log settings supplying `harnesses` and `prefer_harness`.
        getenv: Environment lookup function returning a string value when a
            variable is present or `None` when absent.

    Returns:
        The resolved `DeliveryThresholds`.
    """
    matches = _matched_harnesses(log, getenv)
    if not matches:
        explicit = bundle.size_threshold
        auto = explicit if explicit is not None else DEFAULT_SIZE_THRESHOLD
        return DeliveryThresholds(
            harness_detected=False,
            auto_threshold=auto,
            explicit_threshold=explicit,
        )
    return _resolve_matched_thresholds(matches, bundle, log, getenv)


def resolve_delivery_target(
    *,
    output: str | Literal[False] | None,
    inline: bool,
    output_bytes: int,
    thresholds: DeliveryThresholds,
) -> DeliveryTarget:
    """Choose inline, temporary-file, or explicit-file delivery for rendered output.

    Args:
        output: Parsed `--output` option (`False` if omitted, `None` if bare,
            or explicit path string).
        inline: Whether `--inline` was passed.
        output_bytes: Full rendered UTF-8 byte length.
        thresholds: Resolved harness presence and byte thresholds.

    Returns:
        The resolved `DeliveryTarget` variant.
    """
    if inline:
        return InlineTarget()
    match output:
        case None:
            return TempFileTarget()
        case str() as path:
            return ExplicitFileTarget(path=path)
        case False if (
            thresholds.harness_detected and output_bytes > thresholds.auto_threshold
        ):
            return TempFileTarget()
        case _:
            return InlineTarget()


def _output_path(value: str) -> str:
    """Accept only a non-empty path string for `--output`."""
    if value:
        return value
    from argparse import ArgumentTypeError

    message = "output path cannot be empty"
    raise ArgumentTypeError(message)


def add_delivery_options(parser: ArgumentParser, *, noun: str) -> None:
    """Register mutually exclusive `--output [<path>]` and `--inline` options.

    Args:
        parser: The command subparser to configure.
        noun: Singular output noun used in flag help text (for example
            `"bundle"` or `"description"`).
    """
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument(
        "--output",
        nargs="?",
        const=None,
        default=False,
        type=_output_path,
        metavar="<path>",
        help=f"Write the {noun} to a file and print its path.",
    )
    delivery.add_argument(
        "--inline",
        action="store_true",
        help=f"Write the {noun} inline to stdout even in a harness.",
    )
