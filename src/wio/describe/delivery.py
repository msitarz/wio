# SPDX-License-Identifier: Apache-2.0
"""Best-effort settings and file delivery for `wio describe`."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from wio.errors import WioError
from wio.formats import TomlSyntaxError, decode_toml
from wio.formats.delivery import (
    DEFAULT_SIZE_THRESHOLD,
    DeliveryTarget,
    ExplicitFileTarget,
    InlineTarget,
    TempFileTarget,
    spill_note,
)
from wio.models.config import Bundle, BundleHarness, Harness, Log
from wio.models.frozen import freeze

if TYPE_CHECKING:
    from wio.env.ports import Directories, Environment
    from wio.io.ports import FileSystem, Repository, Stdio

type OutputFormat = Literal["text", "json"]
"""Rendered output format selecting `.txt` or `.json` temp-file extensions."""

_CONFIG_PATH = Path(".agents/wio/config.toml")

__all__ = [
    "DEFAULT_SIZE_THRESHOLD",
    "DescribeServices",
    "DescribeSettings",
    "OutputFormat",
    "deliver_output",
    "read_describe_settings",
]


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
    """Best-effort bundle and log settings resolved without failing offline.

    Attributes:
        bundle: Best-effort bundle threshold settings.
        log: Best-effort log harness and preference settings.
    """

    bundle: Bundle
    log: Log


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


def _parse_bundle_harness(raw: object) -> BundleHarness | None:
    """Parse one `[bundle.harnesses.<name>]` table, or return `None` when invalid."""
    if not isinstance(raw, Mapping):
        return None
    if "size_threshold" not in raw:
        return BundleHarness()
    value = raw["size_threshold"]
    return BundleHarness(size_threshold=value) if type(value) is int else None


def _parse_bundle_harnesses(
    bundle: Mapping[str, object],
) -> frozendict[str, BundleHarness]:
    """Parse valid `[bundle.harnesses.<name>]` entries best-effort."""
    raw_harnesses = bundle.get("harnesses")
    if not isinstance(raw_harnesses, Mapping):
        return frozendict()
    harnesses: dict[str, BundleHarness] = {}
    for name, raw in raw_harnesses.items():
        if isinstance(name, str) and (parsed := _parse_bundle_harness(raw)) is not None:
            harnesses[name] = parsed
    return freeze(harnesses)


def _parse_bundle(data: Mapping[str, object]) -> Bundle:
    """Extract best-effort `Bundle` threshold settings from decoded TOML."""
    raw = data.get("bundle")
    if not isinstance(raw, Mapping):
        return Bundle()
    value = raw.get("size_threshold")
    size_threshold = value if type(value) is int else None
    return Bundle(
        size_threshold=size_threshold,
        harnesses=_parse_bundle_harnesses(raw),
    )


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


def _parse_harnesses(log: Mapping[str, object]) -> dict[str, Harness]:
    """Merge valid configured `[log.harnesses.<name>]` entries over built-ins."""
    harnesses = dict(Log().harnesses)
    raw_harnesses = log.get("harnesses")
    if not isinstance(raw_harnesses, Mapping):
        return harnesses
    for name, raw in raw_harnesses.items():
        if isinstance(name, str) and (parsed := _parse_harness(raw)) is not None:
            harnesses[name] = parsed
    return harnesses


def _parse_prefer_harness(log: Mapping[str, object]) -> tuple[str, ...]:
    """Parse a valid `log.prefer_harness` list best-effort."""
    parsed = _str_tuple(log.get("prefer_harness"))
    return parsed if parsed is not None else ()


def _parse_log(data: Mapping[str, object]) -> Log:
    """Extract best-effort `Log` harness and preference settings from TOML."""
    raw = data.get("log")
    if not isinstance(raw, Mapping):
        return Log()
    return Log(
        harnesses=freeze(_parse_harnesses(raw)),
        prefer_harness=_parse_prefer_harness(raw),
    )


def read_describe_settings(
    repository: Repository,
    files: FileSystem,
) -> DescribeSettings:
    """Resolve `Bundle` and `Log` delivery settings best-effort.

    Falls back per field to `Bundle()` and built-in `Log()` defaults whenever
    the working directory is outside a repository, the config file is missing
    or unreadable, TOML parsing fails, or values are invalid.

    Args:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used to read `.agents/wio/config.toml`.

    Returns:
        Best-effort `DescribeSettings` for shared threshold resolution.
    """
    data = _load_raw_config(repository, files)
    if data is None:
        return DescribeSettings(bundle=Bundle(), log=Log())
    return DescribeSettings(
        bundle=_parse_bundle(data),
        log=_parse_log(data),
    )


def _temp_destination(
    text: str,
    *,
    label: str,
    output_format: OutputFormat,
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
    extension = "json" if output_format == "json" else "txt"
    return temporary / "wio" / "describe" / f"{label}-{digest}.{extension}"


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
    label: str,
    output_format: OutputFormat,
    stdio: Stdio,
    files: FileSystem,
    directories: Directories,
) -> None:
    """Write rendered `wio describe` output to `target` or raise `WioError`.

    Writes nothing to `stdio.stdout` when file delivery fails, and emits a
    `spill_note` to `stdio.stderr` only after `TempFileTarget(auto=True)`
    writes successfully.

    Args:
        text: Rendered text or single-line JSON output ending in a newline.
        target: Resolved shared `DeliveryTarget` variant.
        label: Command name or `"engine"` used to name temporary files.
        output_format: `"text"` or `"json"` selecting `.txt` or `.json`.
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
        case TempFileTarget(auto=auto):
            destination = _temp_destination(
                text,
                label=label,
                output_format=output_format,
                directories=directories,
            )
            displayed = str(destination)
            _write_and_report(
                destination,
                displayed,
                text,
                stdio=stdio,
                files=files,
            )
            if auto:
                stdio.stderr.write(spill_note(len(text.encode("utf-8")), displayed))
        case ExplicitFileTarget(path=path):
            _write_and_report(
                Path(path),
                path,
                text,
                stdio=stdio,
                files=files,
            )
