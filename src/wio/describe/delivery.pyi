# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for `wio describe` best-effort settings and file delivery."""

from dataclasses import dataclass
from typing import Literal

from wio.env.ports import Directories, Environment
from wio.formats.delivery import DEFAULT_SIZE_THRESHOLD as DEFAULT_SIZE_THRESHOLD
from wio.formats.delivery import DeliveryTarget
from wio.io.ports import FileSystem, Repository, Stdio
from wio.models.config import Bundle, Log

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
    """Best-effort bundle and log settings resolved without failing offline.

    Guarantees:
        - `bundle` carries best-effort `size_threshold` and per-harness
          `harnesses` overrides from `.agents/wio/config.toml`, falling back to
          `Bundle()` when offline, missing, or invalid.
        - `log` starts from built-in `Log().harnesses`, merges valid configured
          `[log.harnesses.<name>]` entries, and carries valid `prefer_harness`
          values, falling back to `Log()` on failure.
    """

    bundle: Bundle
    log: Log

def read_describe_settings(
    repository: Repository,
    files: FileSystem,
) -> DescribeSettings:
    """Resolve `Bundle` and `Log` delivery settings best-effort.

    Guarantees:
        - Never raises for missing git repositories (`RuntimeError`), missing or
          unreadable config files (`OSError`, `UnicodeDecodeError`), malformed
          TOML (`TomlSyntaxError`), or invalid config values.
        - Falls back per field to `Bundle()` and built-in `Log()` defaults
          whenever project config cannot supply valid values.

    Args:
        repository: Repository port used to probe for a repository root.
        files: Filesystem port used to read `.agents/wio/config.toml`.

    Returns:
        Best-effort `DescribeSettings` for shared threshold resolution.
    """
    ...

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
    r"""Write rendered `wio describe` output to `target` or raise `WioError`.

    Guarantees:
        - For `InlineTarget`, writes `text` to `stdio.stdout` and creates no
          file.
        - For `TempFileTarget`, creates and writes a deterministic `.txt` or
          `.json` file under `<temp_dir>/wio/describe/` named from `label`,
          `output_format`, and content, and writes only its one-line path to
          `stdio.stdout`.
        - For `TempFileTarget(auto=True)`, writes `spill_note` with the UTF-8
          byte length of `text` and the displayed path to `stdio.stderr` only
          after the file write succeeds. `TempFileTarget(auto=False)`,
          `ExplicitFileTarget`, `InlineTarget`, and failed writes emit no
          spill note.
        - For `ExplicitFileTarget`, writes `text` to `Path(target.path)` and
          writes `f"{target.path}\n"` to `stdio.stdout`.
        - Never writes partial output to `stdio.stdout` when file delivery
          fails.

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
    ...
