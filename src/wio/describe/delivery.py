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
from wio.models.config import DEFAULT_HARNESSES, Bundle, BundleHarness, Harness
from wio.models.frozen import freeze

if TYPE_CHECKING:
    from collections.abc import Callable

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
    """Best-effort bundle and harness settings resolved without failing offline.

    Attributes:
        bundle: Best-effort bundle threshold settings.
        harnesses: Best-effort harness definitions merged over built-ins.
        prefer_harness: Best-effort harness preference order.
    """

    bundle: Bundle
    harnesses: frozendict[str, Harness]
    prefer_harness: tuple[str, ...]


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


def _parse_named[T](
    raw_entries: object, parse: Callable[[object], T | None]
) -> dict[str, T]:
    """Parse string-keyed entries from `raw_entries`, skipping invalid ones."""
    if not isinstance(raw_entries, Mapping):
        return {}
    parsed: dict[str, T] = {}
    for name, raw in raw_entries.items():
        if isinstance(name, str) and (item := parse(raw)) is not None:
            parsed[name] = item
    return parsed


def _parse_bundle_harnesses(
    bundle: Mapping[str, object],
) -> frozendict[str, BundleHarness]:
    """Parse valid `[bundle.harnesses.<name>]` entries best-effort."""
    return freeze(_parse_named(bundle.get("harnesses"), _parse_bundle_harness))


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


def _optional_str_tuple(raw: Mapping[str, object], key: str) -> tuple[str, ...] | None:
    """Return a string tuple for `key`, `()` when omitted, or `None` if invalid."""
    if key not in raw:
        return ()
    return _str_tuple(raw[key])


def _parse_harness(raw: object) -> Harness | None:
    """Parse one `[harnesses.<name>]` table, or return `None` when invalid."""
    if not isinstance(raw, Mapping):
        return None
    session = _str_tuple(raw.get("session"))
    if not session:
        return None
    parent = _optional_str_tuple(raw, "parent")
    root = _optional_str_tuple(raw, "root")
    if parent is None or root is None:
        return None
    return Harness(session=session, parent=parent, root=root)


def _parse_harnesses(data: Mapping[str, object]) -> frozendict[str, Harness]:
    """Merge valid configured `[harnesses.<name>]` entries over built-ins."""
    parsed = _parse_named(data.get("harnesses"), _parse_harness)
    return freeze(dict(DEFAULT_HARNESSES) | parsed)


def _parse_prefer_harness(data: Mapping[str, object]) -> tuple[str, ...]:
    """Parse a valid top-level `prefer_harness` list best-effort."""
    parsed = _str_tuple(data.get("prefer_harness"))
    return parsed if parsed is not None else ()


def read_describe_settings(
    repository: Repository,
    files: FileSystem,
) -> DescribeSettings:
    """Resolve `Bundle` and top-level harness delivery settings best-effort.

    Falls back per field to `Bundle()`, `DEFAULT_HARNESSES`, and `()` whenever
    the working directory is outside a repository, the config file is missing
    or unreadable, TOML parsing fails, or values are invalid. Ignores removed
    `[log.harnesses]` and `[log] prefer_harness` keys.

    Args:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used to read `.agents/wio/config.toml`.

    Returns:
        Best-effort `DescribeSettings` for shared threshold resolution.
    """
    data = _load_raw_config(repository, files)
    if data is None:
        return DescribeSettings(
            bundle=Bundle(),
            harnesses=DEFAULT_HARNESSES,
            prefer_harness=(),
        )
    return DescribeSettings(
        bundle=_parse_bundle(data),
        harnesses=_parse_harnesses(data),
        prefer_harness=_parse_prefer_harness(data),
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
