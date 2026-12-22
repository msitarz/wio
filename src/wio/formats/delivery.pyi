# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for shared harness detection, thresholds, and delivery targets."""

from argparse import ArgumentParser
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from wio.models.config import Bundle, Harness, SessionMode, Stage

type OutputOption = str | Literal[False] | None
"""Parsed `--output` option: `False` if omitted, `None` if bare, or explicit path."""

DEFAULT_SIZE_THRESHOLD: int
"""Fallback UTF-8 byte threshold (`4096`) for harness auto-delivery when unset."""

@dataclass(frozen=True)
class DeliveryThresholds:
    """Resolved harness detection and byte thresholds for output delivery.

    Guarantees:
        - `harness_detected` is `True` if and only if at least one harness in
          `harnesses` has a `session` variable present via `getenv`
          (including empty string values, matching `wio.log.identify`).
        - `auto_threshold` is always an integer byte limit used to trigger
          automatic temporary-file delivery in harness sessions (falling back
          to `DEFAULT_SIZE_THRESHOLD` when no configured threshold applies).
        - `explicit_threshold` is the configured byte limit for inline
          `size_warning` checks, or `None` when no configured threshold applies.
    """

    harness_detected: bool
    auto_threshold: int
    explicit_threshold: int | None

@dataclass(frozen=True)
class InlineTarget:
    """Delivery variant writing rendered output directly to standard output.

    Guarantees:
        - Creates no temporary or output files on disk.
    """

@dataclass(frozen=True)
class TempFileTarget:
    """Delivery variant writing rendered output to a default temporary file.

    Guarantees:
        - Selected for bare `--output` (`auto=False`) or when a detected harness
          exceeds `DeliveryThresholds.auto_threshold` (`auto=True`).
        - Defaults `auto` to `False` so `TempFileTarget()` remains compatible
          with bare `--output` callers.
        - Suppresses inline `wio context` body-size warnings.
    """

    auto: bool = False

@dataclass(frozen=True)
class ExplicitFileTarget:
    """Delivery variant writing rendered output to a caller-supplied path.

    Guarantees:
        - Preserves `path` verbatim for writing and printing to standard output.
        - Suppresses inline `wio context` body-size warnings.
    """

    path: str

type DeliveryTarget = InlineTarget | TempFileTarget | ExplicitFileTarget
"""Algebraic data type for the resolved output delivery destination."""

@dataclass(frozen=True)
class ResolvedStage:
    """Effective stage settings resolved for the active harness environment.

    Guarantees:
        - `session` is `"any"` or `"fresh"`.
        - `next_metadata` is a non-empty string or `None` (`""` is normalized
          to `None`).
    """

    session: SessionMode
    next_metadata: str | None

def resolve_active_harness(
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> str | None:
    """Resolve the single active harness name from config and environment.

    Guarantees:
        - Matches harnesses whose `session` variables are present (`getenv(var)
          is not None`, including `""`), matching `wio.log.identify` and
          `resolve_delivery_thresholds` semantics without emitting warnings or
          writing log events.
        - Returns the sole matched harness name when exactly one harness
          matches.
        - When multiple harnesses match, returns the first preferred match from
          `WIO_PREFER_HARNESS` (taking precedence over `prefer_harness`,
          with `"none"` clearing preference and unknown override names ignored
          silently without falling back to `prefer_harness`).
        - Returns `None` when no harness matches or when multiple harnesses
          match with no resolving preference.
        - Pure, deterministic, and never raises for unknown harness names or
          unusual environment values.

    Args:
        harnesses: Effective harness definitions keyed by name.
        prefer_harness: Configured harness preference order for nested runs.
        getenv: Environment lookup function returning a string value when a
            variable is present or `None` when absent.

    Returns:
        The resolved harness name, or `None` when unmatched or ambiguous.
    """
    ...

def resolve_stage_settings(
    stage: Stage,
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> ResolvedStage:
    """Resolve effective stage `session` and `next_metadata` for the active harness.

    Guarantees:
        - Matches harnesses whose `session` variables are present (`getenv(var)
          is not None`, including `""`), matching `wio.log.identify` and
          `resolve_delivery_thresholds` semantics without emitting warnings or
          writing log events.
        - Selects a single active harness `h` when either one harness matches,
          or multiple harnesses match and `WIO_PREFER_HARNESS` (taking
          precedence over `prefer_harness`, with `"none"` clearing
          preference and unknown override names ignored silently without
          falling back to `prefer_harness`) selects `h`.
        - When a single harness `h` resolves and `h` is configured in
          `stage.harnesses`, uses `override.session` when not `None` else
          `stage.session`, and uses `override.next_metadata` when not `None`
          else `stage.next_metadata`.
        - Otherwise (no harness matches, two or more harnesses match with no
          resolving preference, or `h` is absent from `stage.harnesses`) falls
          back to `stage.session` and `stage.next_metadata`.
        - Normalizes empty-string `next_metadata` (`""`) to `None`.
        - Pure, deterministic, and never raises for unknown harness names or
          unusual environment values.

    Args:
        stage: Effective stage configuration, including optional per-harness
            overrides.
        harnesses: Effective harness definitions keyed by name.
        prefer_harness: Configured harness preference order for nested runs.
        getenv: Environment lookup function returning a string value when a
            variable is present or `None` when absent.

    Returns:
        The resolved `ResolvedStage`.
    """
    ...

def resolve_delivery_thresholds(
    bundle: Bundle,
    harnesses: Mapping[str, Harness],
    prefer_harness: tuple[str, ...],
    getenv: Callable[[str], str | None],
) -> DeliveryThresholds:
    """Resolve harness presence and effective delivery thresholds from config and env.

    Guarantees:
        - Matches harnesses whose `session` variables are present (`getenv(var)
          is not None`, including `""`), matching `wio.log.identify` semantics
          without emitting warnings or writing log events.
        - When no harness matches, returns `harness_detected=False`,
          `explicit_threshold=bundle.size_threshold`, and `auto_threshold`
          equal to `bundle.size_threshold` if not `None` else
          `DEFAULT_SIZE_THRESHOLD`.
        - When one harness `h` matches, or multiple harnesses match and
          `WIO_PREFER_HARNESS` (taking precedence over `prefer_harness`,
          with `"none"` clearing preference and unknown override names ignored
          silently without falling back to `prefer_harness`) selects `h`,
          returns `harness_detected=True`, `explicit_threshold` equal to
          `bundle.harnesses[h].size_threshold` when set else
          `bundle.size_threshold`, and `auto_threshold` equal to
          `explicit_threshold` when not `None` else `DEFAULT_SIZE_THRESHOLD`.
        - When two or more harnesses match with no resolving preference,
          returns `harness_detected=True`, `auto_threshold` equal to the
          minimum of `(configured(m) if not None else DEFAULT_SIZE_THRESHOLD)`
          across all matched harnesses `m`, and `explicit_threshold` equal to
          the minimum of all non-`None` `configured(m)` values across matched
          harnesses (or `None` when none are configured).
        - Pure, deterministic, and never raises for unknown harness names or
          unusual environment values.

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
    ...

def resolve_delivery_target(
    *,
    output: OutputOption,
    inline: bool,
    output_bytes: int,
    thresholds: DeliveryThresholds,
) -> DeliveryTarget:
    """Choose inline, temporary-file, or explicit-file delivery for rendered output.

    Guarantees:
        - `inline=True` always selects `InlineTarget()`.
        - `output is None` (bare `--output`) always selects `TempFileTarget()`.
        - `isinstance(output, str)` always selects `ExplicitFileTarget(output)`.
        - Otherwise (`output is False`) selects `TempFileTarget(auto=True)`
          strictly when `thresholds.harness_detected and output_bytes >
          thresholds.auto_threshold`, and `InlineTarget()` when
          `not thresholds.harness_detected` or
          `output_bytes <= thresholds.auto_threshold`.
        - Pure and deterministic.

    Args:
        output: Parsed `--output` option (`False` if omitted, `None` if bare,
            or explicit path string).
        inline: Whether `--inline` was passed.
        output_bytes: Full rendered UTF-8 byte length.
        thresholds: Resolved harness presence and byte thresholds.

    Returns:
        The resolved `DeliveryTarget` variant.
    """
    ...

def spill_note(output_bytes: int, path: str) -> str:
    r"""Format the stderr notice emitted on automatic harness temp-file spill.

    Guarantees:
        - Returns exactly
          `f"note: wrote {output_bytes} bytes to {path} (pass --inline for stdout).\n"`.
        - Pure, deterministic, and uses the `note:` prefix (never `warning:`
          or `error:`).

    Args:
        output_bytes: UTF-8 byte length of the rendered text written to disk.
        path: Displayed destination path matching standard output.

    Returns:
        One-line `note:` message ending in a newline.
    """
    ...

def add_delivery_options(parser: ArgumentParser, *, noun: str) -> None:
    """Register mutually exclusive `--output [<path>]` and `--inline` options.

    Guarantees:
        - Adds `--output` (`nargs="?"`, `const=None`, `default=False`,
          rejecting `""` via `ArgumentTypeError`) and `--inline`
          (`action="store_true"`) in one mutually exclusive group.
        - Performs no I/O and loads no component modules.

    Args:
        parser: The command subparser to configure.
        noun: Singular output noun used in flag help text (for example
            `"bundle"` or `"description"`).
    """
    ...
