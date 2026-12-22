# SPDX-License-Identifier: Apache-2.0
"""Shared harness detection, thresholds, and delivery target resolution."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from argparse import ArgumentParser
    from collections.abc import Callable, Mapping

    from wio.models.config import Bundle, Harness, SessionMode, Stage

type OutputOption = str | Literal[False] | None
"""Parsed `--output` option: `False` if omitted, `None` if bare, or explicit path."""

DEFAULT_SIZE_THRESHOLD: int = 4096
"""Fallback UTF-8 byte threshold (`4096`) for harness auto-delivery when unset."""

_PREFERENCE_VARIABLE = "WIO_PREFER_HARNESS"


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
    """Delivery variant writing rendered output to a default temporary file.

    Attributes:
        auto: Whether automatic harness redirection selected this target.
    """

    auto: bool = False


@dataclass(frozen=True)
class ExplicitFileTarget:
    """Delivery variant writing rendered output to a caller-supplied path.

    Attributes:
        path: Caller-supplied destination path preserved verbatim.
    """

    path: str


type DeliveryTarget = InlineTarget | TempFileTarget | ExplicitFileTarget
"""Algebraic data type for the resolved output delivery destination."""


@dataclass(frozen=True)
class ResolvedStage:
    """Effective stage settings resolved for the active harness environment.

    Attributes:
        session: Resolved session requirement (`"any"` or `"fresh"`).
        next_metadata: Resolved orchestrator metadata, with `""` normalized
            to `None`.
    """

    session: SessionMode
    next_metadata: str | None


def resolve_active_harness(
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> str | None:
    """Resolve the single active harness name from config and environment.

    Matches `wio.log.identify` presence semantics without emitting warnings or
    writing log events.

    Args:
        harnesses: Effective harness definitions keyed by name.
        prefer_harness: Configured harness preference order for nested runs.
        getenv: Environment lookup function returning a string value when a
            variable is present or `None` when absent.

    Returns:
        The resolved harness name, or `None` when unmatched or ambiguous.
    """
    matches = _matched_harnesses(harnesses, getenv)
    return (
        _select_harness(matches, _preference(harnesses, prefer_harness, getenv))
        if matches
        else None
    )


def resolve_stage_settings(
    stage: Stage,
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> ResolvedStage:
    """Resolve effective stage `session` and `next_metadata` for the active harness.

    Args:
        stage: Effective stage configuration, including optional per-harness
            overrides.
        harnesses: Effective harness map passed to `resolve_active_harness`.
        prefer_harness: Preference order passed to `resolve_active_harness`.
        getenv: Environment lookup passed to `resolve_active_harness`.

    Returns:
        The resolved `ResolvedStage`.
    """
    if not stage.harnesses:
        return ResolvedStage(
            session=stage.session,
            next_metadata=stage.next_metadata or None,
        )
    selected = resolve_active_harness(harnesses, prefer_harness, getenv)
    override = stage.harnesses.get(selected) if selected is not None else None
    if override is None:
        return ResolvedStage(
            session=stage.session,
            next_metadata=stage.next_metadata or None,
        )
    session = override.session if override.session is not None else stage.session
    next_metadata = (
        override.next_metadata
        if override.next_metadata is not None
        else stage.next_metadata
    )
    return ResolvedStage(session=session, next_metadata=next_metadata or None)


def _matched_harnesses(
    harnesses: Mapping[str, Harness], getenv: Callable[[str], str | None]
) -> tuple[str, ...]:
    """Return harness names in config order with a present session variable."""
    return tuple(
        name
        for name, harness in harnesses.items()
        if any(getenv(variable) is not None for variable in harness.session)
    )


def _configured_threshold(harness: str, bundle: Bundle) -> int | None:
    """Return the configured threshold for `harness`, falling back to global."""
    override = bundle.harnesses.get(harness)
    if override is not None and override.size_threshold is not None:
        return override.size_threshold
    return bundle.size_threshold


def _preference(
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> tuple[str, ...]:
    """Resolve the effective harness preference without emitting warnings."""
    value = (getenv(_PREFERENCE_VARIABLE) or "").strip()
    if value == "none":
        return ()
    names = tuple(filter(None, map(str.strip, value.split(","))))
    if not names:
        return prefer_harness
    return tuple(name for name in names if name in harnesses)


def _select_harness(
    matches: tuple[str, ...], preference: tuple[str, ...]
) -> str | None:
    """Select the sole match or the first preferred match, if any."""
    match matches:
        case (sole,):
            return sole
        case _:
            return next((name for name in preference if name in matches), None)


def _resolve_matched_thresholds(
    matches: tuple[str, ...],
    bundle: Bundle,
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> DeliveryThresholds:
    """Resolve thresholds for one or more matched harnesses."""
    selected = _select_harness(matches, _preference(harnesses, prefer_harness, getenv))
    if selected is not None:
        explicit = _configured_threshold(selected, bundle)
        auto = explicit if explicit is not None else DEFAULT_SIZE_THRESHOLD
        return DeliveryThresholds(
            harness_detected=True,
            auto_threshold=auto,
            explicit_threshold=explicit,
        )
    configured = tuple(_configured_threshold(name, bundle) for name in matches)
    explicit_values = tuple(value for value in configured if value is not None)
    return DeliveryThresholds(
        harness_detected=True,
        auto_threshold=min(
            value if value is not None else DEFAULT_SIZE_THRESHOLD
            for value in configured
        ),
        explicit_threshold=min(explicit_values) if explicit_values else None,
    )


def resolve_delivery_thresholds(
    bundle: Bundle,
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> DeliveryThresholds:
    """Resolve harness presence and effective delivery thresholds from config and env.

    Matches `wio.log.identify` presence semantics without emitting warnings or
    writing log events.

    Args:
        bundle: Effective bundle settings, including optional global and
            per-harness `size_threshold` overrides.
        harnesses: Effective harness definitions keyed by name.
        prefer_harness: Configured harness preference order for nested runs.
        getenv: Environment lookup function returning a string value when a
            variable is present or `None` when absent.

    Returns:
        The resolved `DeliveryThresholds`.
    """
    matches = _matched_harnesses(harnesses, getenv)
    if not matches:
        explicit = bundle.size_threshold
        auto = explicit if explicit is not None else DEFAULT_SIZE_THRESHOLD
        return DeliveryThresholds(
            harness_detected=False,
            auto_threshold=auto,
            explicit_threshold=explicit,
        )
    return _resolve_matched_thresholds(
        matches, bundle, harnesses, prefer_harness, getenv
    )


def resolve_delivery_target(
    *,
    output: OutputOption,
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
            return TempFileTarget(auto=True)
        case _:
            return InlineTarget()


def spill_note(output_bytes: int, path: str) -> str:
    """Format the stderr notice emitted on automatic harness temp-file spill.

    Args:
        output_bytes: UTF-8 byte length of the rendered text written to disk.
        path: Displayed destination path matching standard output.

    Returns:
        One-line `note:` message ending in a newline.
    """
    return f"note: wrote {output_bytes} bytes to {path} (pass --inline for stdout).\n"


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
