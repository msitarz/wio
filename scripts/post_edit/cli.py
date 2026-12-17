# SPDX-License-Identifier: Apache-2.0
"""CLI orchestration and harness response formatting for the post-edit hook."""

import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.post_edit.git_guard import validate_repo_git_worktrees
from scripts.post_edit.payload import (
    extract_edit_paths,
    extract_shell_edit_paths,
    normalize_path,
    parse_payload,
    resolve_repo_root,
)
from scripts.post_edit.runner import Mode, Runner, run_subprocess

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_ANTIGRAVITY_HEADER = "File saved, but post-edit checks reported issues:\n"


def format_response(mode: Mode, errors: Sequence[str]) -> tuple[int, str, str]:
    """Format hook exit code, stdout, and stderr for the target harness protocol.

    Args:
        mode: Harness mode (`claude`, `codex`, or `antigravity`).
        errors: Collected diagnostic blocks.

    Returns:
        `(exit_code, stdout, stderr)` tuple.
    """
    combined = "\n\n".join(errors)
    match mode:
        case "antigravity":
            if combined:
                body = json.dumps({"overwriteResult": _ANTIGRAVITY_HEADER + combined})
                return 0, f"{body}\n", ""
            return 0, "{}\n", ""
        case "claude" | "codex":
            if combined:
                return 2, "", f"{combined}\n"
            return 0, "", ""


def _run_edit_checks(
    normalized: tuple[str, ...], repo_root: Path, runner: Runner
) -> list[str]:
    """Import and run per-file and `wio` checks only when files were edited.

    Args:
        normalized: Normalized edited file paths.
        repo_root: Repository root directory.
        runner: Subprocess runner.

    Returns:
        Collected per-file and `wio` diagnostics.
    """
    if not normalized:
        return []
    from scripts.post_edit.checks import (
        check_edited_file,
        run_wio_check,
        wio_check_targets,
    )

    errors = [
        msg
        for raw in normalized
        for msg in check_edited_file(Path(raw), repo_root, runner)
    ]
    errors.extend(
        msg
        for check_root, topics in wio_check_targets(normalized, repo_root)
        if (msg := run_wio_check(topics, check_root, repo_root, runner)) is not None
    )
    return errors


def process_payload(
    mode: Mode,
    payload: Mapping[str, object],
    repo_root: Path,
    runner: Runner = run_subprocess,
) -> tuple[int, str, str]:
    """Run all applicable post-edit checks for `payload` and format the response.

    Args:
        mode: Harness mode (`claude`, `codex`, or `antigravity`).
        payload: Decoded `PostToolUse` JSON payload.
        repo_root: Repository root directory.
        runner: Subprocess runner (injectable for fast unit tests).

    Returns:
        `(exit_code, stdout, stderr)` response for the harness.
    """
    guard_errors = validate_repo_git_worktrees(repo_root)
    raw_paths = extract_edit_paths(payload) or extract_shell_edit_paths(
        payload, repo_root, runner
    )
    normalized = tuple(normalize_path(p, mode, repo_root) for p in raw_paths)
    extra_guard = validate_repo_git_worktrees(repo_root, normalized, skip_primary=True)
    errors = [
        *guard_errors,
        *extra_guard,
        *_run_edit_checks(normalized, repo_root, runner),
    ]
    return format_response(mode, errors)


def _parse_mode(argv: Sequence[str]) -> Mode:
    """Parse the CLI harness mode argument, defaulting to `claude`.

    Args:
        argv: Command-line arguments excluding program name.

    Returns:
        Validated harness mode literal.
    """
    arg = argv[0] if argv else "claude"
    match arg:
        case "claude" | "codex" | "antigravity":
            return arg
        case _:
            return "claude"


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for `scripts/post_edit_hook.py`.

    Sets `UV_NO_SYNC=1` and `UV_OFFLINE=1` defaults, parses stdin JSON, runs
    matching checks, writes harness-formatted output, and returns the exit code.

    Args:
        argv: Optional CLI argument list (defaults to `sys.argv[1:]`).

    Returns:
        Process exit code (`0` or `2`).
    """
    os.environ.setdefault("UV_NO_SYNC", "1")
    os.environ.setdefault("UV_OFFLINE", "1")
    mode = _parse_mode(sys.argv[1:] if argv is None else argv)
    payload = parse_payload(sys.stdin.read())
    repo_root = resolve_repo_root(mode, payload)
    code, out, err = process_payload(mode, payload, repo_root)
    if out:
        sys.stdout.write(out)
    if err:
        sys.stderr.write(err)
    return code
