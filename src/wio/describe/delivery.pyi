# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for `wio describe` settings, harness detection, and delivery."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from wio.env.ports import Directories, Environment
from wio.io.ports import FileSystem, Repository, Stdio
from wio.models.config import Harness

DEFAULT_SIZE_THRESHOLD: int
"""Fallback UTF-8 byte threshold (`4096`) when unset, offline, or invalid."""

type OutputFormat = Literal["text", "json"]
"""Rendered output format selecting `.txt` or `.json` temp-file extensions."""

@dataclass(frozen=True)
class DescribeServices:
    """Ports used by `DescribeCommand` for best-effort config and file delivery.

    Guarantees:
        - Never writes clone event logs or mutates the git repository.
        - All members are shared ports from `wio.io.ports` and `wio.env.ports`.
    """

    repository: Repository
    files: FileSystem
    environment: Environment
    directories: Directories

@dataclass(frozen=True)
class DescribeSettings:
    """Best-effort threshold and harness mapping resolved without failing offline.

    Guarantees:
        - `threshold` equals `bundle.size_threshold` from `.agents/wio/config.toml`
          when readable and an exact `int` (not `bool`), otherwise
          `DEFAULT_SIZE_THRESHOLD` (`4096`).
        - `harnesses` starts from built-in `Log().harnesses` and merges valid
          configured `[log.harnesses.<name>]` entries when readable.
    """

    threshold: int
    harnesses: Mapping[str, Harness]

@dataclass(frozen=True)
class InlineTarget:
    """Delivery variant writing rendered output directly to `stdio.stdout`.

    Guarantees:
        - Creates no temporary or output files on disk.
    """

@dataclass(frozen=True)
class TempFileTarget:
    """Delivery variant writing rendered output under `$TMPDIR/wio/describe/`.

    Guarantees:
        - Selects a deterministic `.txt` or `.json` filename from `label`,
          `output_format`, and the rendered content without timestamps.
        - Prints only the written file path followed by a newline to `stdout`.
    """

    label: str
    output_format: OutputFormat

@dataclass(frozen=True)
class ExplicitFileTarget:
    r"""Delivery variant writing rendered output to a caller-supplied path.

    Guarantees:
        - Writes to `path` and prints `f"{path}\n"` unchanged to `stdout`.
    """

    path: str

type DeliveryTarget = InlineTarget | TempFileTarget | ExplicitFileTarget
"""Algebraic data type for the resolved `wio describe` output destination."""

def read_describe_settings(
    repository: Repository,
    files: FileSystem,
) -> DescribeSettings:
    """Resolve `bundle.size_threshold` and `log.harnesses` best-effort.

    Guarantees:
        - Never raises for missing git repositories (`RuntimeError`), missing or
          unreadable config files (`OSError`, `UnicodeDecodeError`), malformed
          TOML (`TomlSyntaxError`), or invalid config values.
        - Falls back to `DEFAULT_SIZE_THRESHOLD` (`4096`) and built-in
          `Log().harnesses` whenever project config cannot supply valid values.

    Args:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used to read `.agents/wio/config.toml`.

    Returns:
        Best-effort `DescribeSettings` for threshold and harness checks.
    """
    ...

def has_harness_session(
    harnesses: Mapping[str, Harness],
    environment: Environment,
) -> bool:
    """Determine whether any harness session environment variable is set.

    Guarantees:
        - Returns `True` if any harness in `harnesses` has at least one
          configured `session` variable present in `environment` (matching
          `wio.log.identify` presence semantics, including empty strings and
          ambiguous multi-harness environments with `WIO_PREFER_HARNESS=none`).
        - Returns `False` for human callers when no harness session variable is
          present.
        - Never emits `stderr` warnings or writes log events.

    Args:
        harnesses: Effective harness mapping by name.
        environment: Environment variable lookup port.

    Returns:
        `True` for a harness caller, `False` for a human caller.
    """
    ...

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

    Guarantees:
        - `inline=True` always selects `InlineTarget()`.
        - `output is None` (bare `--output`) always selects
          `TempFileTarget(label, output_format)`.
        - `isinstance(output, str)` always selects `ExplicitFileTarget(output)`.
        - Otherwise selects `TempFileTarget(label, output_format)` strictly
          when `harness_detected and output_bytes > settings.threshold`, and
          `InlineTarget()` when `not harness_detected` or
          `output_bytes <= settings.threshold`.
        - Pure and deterministic.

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
    ...

def deliver_output(
    text: str,
    target: DeliveryTarget,
    *,
    stdio: Stdio,
    files: FileSystem,
    directories: Directories,
) -> None:
    r"""Write rendered `wio describe` output to `target` or raise `WioError`.

    Guarantees:
        - For `InlineTarget`, writes `text` to `stdio.stdout` and creates no
          file.
        - For `TempFileTarget`, creates and writes a deterministic `.txt` or
          `.json` file under `<temp_dir>/wio/describe/` and writes only its
          one-line path to `stdio.stdout`.
        - For `ExplicitFileTarget`, writes `text` to `Path(target.path)` and
          writes `f"{target.path}\n"` to `stdio.stdout`.
        - Never writes partial output to `stdio.stdout` when file delivery
          fails.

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
    ...
