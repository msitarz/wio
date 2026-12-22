# SPDX-License-Identifier: Apache-2.0
"""Subprocess runner types and execution helper for post-edit hooks."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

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


def _subprocess_env(args: Sequence[str]) -> dict[str, str] | None:
    """Prepend a venv's `bin` directory to `PATH` for direct tool invocations.

    Args:
        args: Command and arguments about to be executed.

    Returns:
        Copied environment with the venv `bin` directory first in `PATH`, or
        `None` when `args[0]` is not an absolute executable inside a PEP 405
        virtual environment or that directory is already first in `PATH`.
    """
    if not args:
        return None
    exe = Path(args[0])
    if not (exe.is_absolute() and (exe.parent.parent / "pyvenv.cfg").is_file()):
        return None
    prefix = str(exe.parent)
    current = os.environ.get("PATH", "")
    parts = current.split(os.pathsep) if current else []
    if parts[:1] == [prefix]:
        return None
    env = os.environ.copy()
    env["PATH"] = f"{prefix}{os.pathsep}{current}" if current else prefix
    return env


def run_subprocess(args: Sequence[str], cwd: Path) -> CommandResult:
    """Execute `args` in `cwd` and capture its exit code, stdout, and stderr.

    When `args[0]` is a direct binary inside a virtual environment, that
    environment's `bin` directory is prepended to `PATH` so child tool lookups
    (such as `python` spawned by `rumdl`) resolve inside the same environment.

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
            env=_subprocess_env(args),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return CommandResult(returncode=127, stdout="", stderr="")
    return CommandResult(
        returncode=done.returncode, stdout=done.stdout, stderr=done.stderr
    )
