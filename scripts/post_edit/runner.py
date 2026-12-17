# SPDX-License-Identifier: Apache-2.0
"""Subprocess runner types and execution helper for post-edit hooks."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

type Mode = Literal["claude", "codex", "antigravity"]
type Runner = Callable[[Sequence[str], Path], CommandResult]


@dataclass(frozen=True)
class CommandResult:
    """Captured exit code and streams of a subprocess invocation.

    Attributes:
        returncode: Process exit status (127 when the executable is missing).
        stdout: Captured standard output text.
        stderr: Captured standard error text.
    """

    returncode: int
    stdout: str
    stderr: str


def run_subprocess(args: Sequence[str], cwd: Path) -> CommandResult:
    """Execute `args` in `cwd` and capture its exit code, stdout, and stderr.

    Args:
        args: Command and arguments to execute.
        cwd: Working directory for the subprocess.

    Returns:
        Captured `CommandResult`, or exit code 127 when the binary is absent.
    """
    import subprocess

    try:
        done = subprocess.run(
            list(args),
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return CommandResult(returncode=127, stdout="", stderr="")
    return CommandResult(
        returncode=done.returncode, stdout=done.stdout, stderr=done.stderr
    )
