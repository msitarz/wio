# SPDX-License-Identifier: Apache-2.0
"""Best-effort settings, harness detection, and delivery for `wio describe`."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from wio.errors import WioError
from wio.formats import TomlSyntaxError, decode_toml
from wio.models.config import Harness, Log

if TYPE_CHECKING:
    from wio.env.ports import Directories, Environment
    from wio.io.ports import FileSystem, Repository, Stdio

DEFAULT_SIZE_THRESHOLD: int = 4096
"""Fallback UTF-8 byte threshold (`4096`) when unset, offline, or invalid."""

type OutputFormat = Literal["text", "json"]
"""Rendered output format selecting `.txt` or `.json` temp-file extensions."""

_CONFIG_PATH = Path(".agents/wio/config.toml")


@dataclass(frozen=True)
class DescribeServices:
    """Ports used by `DescribeCommand` for best-effort config and file delivery.

    Attributes:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used for config reads and file delivery.
        environment: Environment lookup port for harness session detection.
        directories: Directories port for resolving the temporary directory.
    """

    repository: Repository
    files: FileSystem
    environment: Environment
    directories: Directories


@dataclass(frozen=True)
class DescribeSettings:
    """Best-effort threshold and harness mapping resolved without failing offline.

    Attributes:
        threshold: Active UTF-8 byte limit for automatic harness file delivery.
        harnesses: Effective harness mapping merged over built-in defaults.
    """

    threshold: int
    harnesses: Mapping[str, Harness]


@dataclass(frozen=True)
class InlineTarget:
    """Delivery variant writing rendered output directly to `stdio.stdout`."""


@dataclass(frozen=True)
class TempFileTarget:
    """Delivery variant writing rendered output under `$TMPDIR/wio/describe/`.

    Attributes:
        label: Command name or `"engine"` used to name the temporary file.
        output_format: Rendered format selecting `.txt` or `.json`.
    """

    label: str
    output_format: OutputFormat


@dataclass(frozen=True)
class ExplicitFileTarget:
    """Delivery variant writing rendered output to a caller-supplied path.

    Attributes:
        path: Caller-supplied destination path printed unchanged to `stdout`.
    """

    path: str


type DeliveryTarget = InlineTarget | TempFileTarget | ExplicitFileTarget
"""Algebraic data type for the resolved `wio describe` output destination."""


def _load_raw_config(
    repository: Repository, files: FileSystem
) -> Mapping[str, object] | None:
    """Read and decode `.agents/wio/config.toml`, returning `None` on failure."""
    try:
        root = repository.root()
        text = files.read_text(root / _CONFIG_PATH)
        return decode_toml(text)
    except RuntimeError, OSError, UnicodeDecodeError, TomlSyntaxError:
        return None


def _parse_threshold(data: Mapping[str, object]) -> int:
    """Extract an exact integer `bundle.size_threshold`, or `DEFAULT_SIZE_THRESHOLD`."""
    bundle = data.get("bundle")
    if not isinstance(bundle, Mapping):
        return DEFAULT_SIZE_THRESHOLD
    value = bundle.get("size_threshold")
    return value if type(value) is int else DEFAULT_SIZE_THRESHOLD


def _str_tuple(raw: object) -> tuple[str, ...] | None:
    """Convert a list of strings to a tuple, or return `None` when invalid."""
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        return None
    return tuple(raw)


def _parse_harness(raw: object) -> Harness | None:
    """Parse one `[log.harnesses.<name>]` table, or return `None` when invalid."""
    if not isinstance(raw, Mapping):
        return None
    session = _str_tuple(raw.get("session"))
    if not session:
        return None
    raw_parent = raw.get("parent")
    parent = () if raw_parent is None else _str_tuple(raw_parent)
    if parent is None:
        return None
    return Harness(session=session, parent=parent)


def _parse_harnesses(data: Mapping[str, object]) -> dict[str, Harness]:
    """Merge valid configured `[log.harnesses.<name>]` entries over built-ins."""
    harnesses = dict(Log().harnesses)
    log = data.get("log")
    if not isinstance(log, Mapping):
        return harnesses
    raw_harnesses = log.get("harnesses")
    if not isinstance(raw_harnesses, Mapping):
        return harnesses
    for name, raw in raw_harnesses.items():
        if isinstance(name, str) and (parsed := _parse_harness(raw)) is not None:
            harnesses[name] = parsed
    return harnesses


def read_describe_settings(
    repository: Repository,
    files: FileSystem,
) -> DescribeSettings:
    """Resolve `bundle.size_threshold` and `log.harnesses` best-effort.

    Falls back to `DEFAULT_SIZE_THRESHOLD` and built-in `Log().harnesses`
    whenever the working directory is outside a repository, the config file is
    missing or unreadable, TOML parsing fails, or values are invalid.

    Args:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used to read `.agents/wio/config.toml`.

    Returns:
        Best-effort `DescribeSettings` for threshold and harness checks.
    """
    data = _load_raw_config(repository, files)
    if data is None:
        return DescribeSettings(
            threshold=DEFAULT_SIZE_THRESHOLD,
            harnesses=Log().harnesses,
        )
    return DescribeSettings(
        threshold=_parse_threshold(data),
        harnesses=_parse_harnesses(data),
    )


def has_harness_session(
    harnesses: Mapping[str, Harness],
    environment: Environment,
) -> bool:
    """Determine whether any harness session environment variable is set.

    Matches `wio.log.identify` variable presence semantics, including empty
    strings and ambiguous multi-harness environments, without emitting warnings
    or writing log events.

    Args:
        harnesses: Effective harness mapping by name.
        environment: Environment variable lookup port.

    Returns:
        `True` for a harness caller, `False` for a human caller.
    """
    return any(
        environment.get(variable) is not None
        for harness in harnesses.values()
        for variable in harness.session
    )


def resolve_delivery_target(
    *,
    output: str | Literal[False] | None,
    inline: bool,
    output_bytes: int,
    settings: DescribeSettings,
    harness_detected: bool,
    label: str,
    output_format: OutputFormat,
) -> DeliveryTarget:
    """Choose inline, temporary-file, or explicit-file delivery for output.

    Args:
        output: Parsed `--output` option (`False` if omitted, `None` if bare,
            or explicit path string).
        inline: Whether `--inline` was passed.
        output_bytes: UTF-8 byte length of the rendered output.
        settings: Resolved threshold and harness settings.
        harness_detected: Result of `has_harness_session(...)`.
        label: Command name or `"engine"` used to name temporary files.
        output_format: `"text"` or `"json"`.

    Returns:
        The resolved `DeliveryTarget` variant.
    """
    if inline:
        return InlineTarget()
    match output:
        case None:
            return TempFileTarget(label=label, output_format=output_format)
        case str() as path:
            return ExplicitFileTarget(path=path)
        case False if harness_detected and output_bytes > settings.threshold:
            return TempFileTarget(label=label, output_format=output_format)
        case _:
            return InlineTarget()


def _temp_destination(
    text: str,
    target: TempFileTarget,
    directories: Directories,
) -> Path:
    """Build the deterministic destination under `<temp_dir>/wio/describe/`."""
    try:
        temporary = directories.temp_dir()
    except OSError as error:
        message = (
            f"Cannot write describe output to temporary directory ({error}); "
            "set $TMPDIR or use --output <path> or --inline."
        )
        raise WioError(message) from error
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    extension = "json" if target.output_format == "json" else "txt"
    return temporary / "wio" / "describe" / f"{target.label}-{digest}.{extension}"


def _write_and_report(
    destination: Path,
    displayed: str,
    text: str,
    *,
    stdio: Stdio,
    files: FileSystem,
) -> None:
    """Write `text` to `destination` and print `displayed` on success."""
    try:
        files.write_text(destination, text)
    except OSError as error:
        message = f"Cannot write describe output to {displayed}: {error}"
        raise WioError(message) from error
    stdio.stdout.write(f"{displayed}\n")


def deliver_output(
    text: str,
    target: DeliveryTarget,
    *,
    stdio: Stdio,
    files: FileSystem,
    directories: Directories,
) -> None:
    """Write rendered `wio describe` output to `target` or raise `WioError`.

    Writes nothing to `stdio.stdout` when file delivery fails.

    Args:
        text: Rendered text or single-line JSON output ending in a newline.
        target: Resolved `DeliveryTarget` variant.
        stdio: Standard streams for output.
        files: Filesystem port for writing file outputs.
        directories: Directories port for resolving `$TMPDIR` or system temp.

    Raises:
        WioError: If `$TMPDIR`/system temp dir is unavailable or writing the
            destination file fails, with an error message naming the path.
    """
    match target:
        case InlineTarget():
            stdio.stdout.write(text)
        case TempFileTarget() as temp_target:
            destination = _temp_destination(text, temp_target, directories)
            _write_and_report(
                destination,
                str(destination),
                text,
                stdio=stdio,
                files=files,
            )
        case ExplicitFileTarget(path=path):
            _write_and_report(
                Path(path),
                path,
                text,
                stdio=stdio,
                files=files,
            )
