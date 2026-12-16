#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Post-edit hook shared by Claude Code, OpenAI Codex CLI, and Antigravity.

Usage: `scripts/post_edit_hook.py <claude|codex|antigravity>`

Reads a harness `PostToolUse` JSON payload from standard input, auto-formats
edited Python and Markdown files (including shell edits via `sed`/`gsed`,
`awk`/`gawk`, `perl`, `sd`, `python -c`, `tee`, `mv`, `cp`, or redirection),
runs fast per-file checks (`ruff`, `complexipy`, `pyrefly`, targeted `pytest`,
`rumdl`, and new lint/type suppression detection), and runs matching `wio`
checks (`config`, `rules`, `templates`, `contracts`).
"""

import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tokenize
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

type Mode = Literal["claude", "codex", "antigravity"]
type Runner = Callable[[Sequence[str], Path], CommandResult]

_PATCH_FILE_RE = re.compile(r"\*\*\* (?:Add|Update) File: ([^\r\n]+)")
_DIFF_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
_SUPPRESSION_RE = re.compile(
    r"^#[ \t]*(?:noqa|type:[ \t]*ignore|pyrefly:[ \t]*ignore)(?:[^A-Za-z0-9_-]|$)"
)
_INNER_QUOTES_RE = re.compile(r"'([^'\r\n]+)'|\"([^\"\r\n]+)\"")
_BOUNDARY = r"(?:^|[;&|(])[ \t]*"
_SHELL_EDIT_PATTERNS = (
    re.compile(
        _BOUNDARY
        + r"g?sed[ \t]+(?:[^;&|]*[ \t])?"
        + r"(?:-[A-Za-z]*i(?:[ \t'\".=]|$)|--in-place(?:[ \t=]|$))"
    ),
    re.compile(
        _BOUNDARY
        + r"g?awk[ \t]+(?:[^;&|]*[ \t])?"
        + r"(?:-i[ \t]*inplace|--include[ \t=]inplace)(?:[^A-Za-z0-9_]|$)"
    ),
    re.compile(_BOUNDARY + r"perl[ \t]+(?:[^;&|]*[ \t])?-[A-Za-z]*i(?:[ \t'\".=]|$)"),
    re.compile(_BOUNDARY + r"(?:tee|mv|cp)[ \t]+"),
)
_SD_RE = re.compile(_BOUNDARY + r"sd[ \t]+")
_SD_PREVIEW_RE = re.compile(
    _BOUNDARY
    + r"sd[ \t]+(?:[^;&|]*[ \t])?(?:-[A-Za-z]*p|--preview)(?:[^A-Za-z0-9_-]|$)"
)
_PYTHON_CMD_RE = re.compile(
    _BOUNDARY + r"(?:uv[ \t]+run[ \t]+(?:[^;&|]*[ \t])?)?python(?:[0-9.]*)?[ \t]+"
)
_PYTHON_WRITE_RE = re.compile(
    r"(?:\.write_text\(|\.write_bytes\(|\.write\(|\.writelines\("
    r"|open\([^)]*['\"][wax]|open\([^)]*mode=['\"][wax]|open\([^)]*['\"]r\+"
    r"|os\.replace\(|shutil\.(?:move|copy)|fileinput|inplace[ \t]*=[ \t]*True)"
)
_CHECKABLE_SUFFIXES = frozenset({".py", ".pyi", ".md"})
_WIO_TOPIC_ORDER = ("config", "rules", "templates", "contracts")
_ANTIGRAVITY_HEADER = "File saved, but post-edit checks reported issues:\n"
_REDIRECT_DELIMS = frozenset(" \t\r\n;|&()<>")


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


def parse_payload(raw: str) -> dict[str, object]:
    """Decode a JSON object payload from stdin, returning `{}` on invalid input.

    Args:
        raw: Raw text read from standard input.

    Returns:
        Decoded mapping when valid JSON object, otherwise an empty dict.
    """
    if not raw.strip():
        return {}
    try:
        data: object = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _as_mapping(value: object) -> Mapping[str, object]:
    """Return `value` when it is a dict, otherwise an empty mapping.

    Args:
        value: Arbitrary decoded JSON value.

    Returns:
        Mapping view of `value` or `{}`.
    """
    return value if isinstance(value, dict) else {}


def _non_empty_str(value: object) -> str | None:
    """Return `value` when it is a non-empty string, otherwise `None`.

    Args:
        value: Arbitrary decoded JSON value.

    Returns:
        The string if non-empty, else `None`.
    """
    return value if isinstance(value, str) and value else None


def _has_tool_error(payload: Mapping[str, object]) -> bool:
    """Tell whether the payload reports a failed tool call.

    Args:
        payload: Decoded `PostToolUse` JSON object.

    Returns:
        `True` when `payload["error"]` is a non-empty string.
    """
    return _non_empty_str(payload.get("error")) is not None


def _patch_paths(tool_input: Mapping[str, object]) -> list[str]:
    """Extract edited file paths from Codex `apply_patch` text fields.

    Args:
        tool_input: Decoded `tool_input` mapping from the payload.

    Returns:
        Paths declared in `*** Add File:` or `*** Update File:` headers.
    """
    raw = _non_empty_str(tool_input.get("patch")) or _non_empty_str(
        tool_input.get("input")
    )
    return [] if raw is None else _PATCH_FILE_RE.findall(raw)


def _modified_paths(tool_response: Mapping[str, object]) -> list[str]:
    """Extract string entries from `tool_response.files_modified`.

    Args:
        tool_response: Decoded `tool_response` mapping.

    Returns:
        Non-empty path strings from `files_modified`.
    """
    modified = tool_response.get("files_modified")
    if not isinstance(modified, list):
        return []
    return [item for item in modified if isinstance(item, str) and item]


def _operation_paths(tool_input: Mapping[str, object]) -> list[str]:
    """Extract `path` fields from `tool_input.operations`.

    Args:
        tool_input: Decoded `tool_input` mapping.

    Returns:
        Non-empty operation path strings.
    """
    operations = tool_input.get("operations")
    if not isinstance(operations, list):
        return []
    return [
        path
        for op in operations
        if (path := _non_empty_str(_as_mapping(op).get("path"))) is not None
    ]


def extract_edit_paths(payload: Mapping[str, object]) -> tuple[str, ...]:
    """Extract deduplicated edited file paths from a harness `PostToolUse` payload.

    Args:
        payload: Decoded `PostToolUse` JSON object.

    Returns:
        Unique non-empty file paths in encounter order, or `()` on tool error.
    """
    if _has_tool_error(payload):
        return ()
    tool_args = _as_mapping(_as_mapping(payload.get("toolCall")).get("args"))
    tool_response = _as_mapping(payload.get("tool_response"))
    tool_input = _as_mapping(payload.get("tool_input"))
    candidates = (
        tool_args.get("Path"),
        tool_args.get("TargetFile"),
        tool_response.get("filePath"),
        tool_input.get("file_path"),
    )
    raw_paths = [p for c in candidates if (p := _non_empty_str(c)) is not None]
    raw_paths.extend(_modified_paths(tool_response))
    raw_paths.extend(_operation_paths(tool_input))
    raw_paths.extend(_patch_paths(tool_input))
    return tuple(dict.fromkeys(raw_paths))


def extract_shell_command(payload: Mapping[str, object]) -> str | None:
    """Extract the executed command line from a shell-tool payload.

    Args:
        payload: Decoded `PostToolUse` JSON object.

    Returns:
        Command string when present and the tool did not error, else `None`.
    """
    if _has_tool_error(payload):
        return None
    tool_args = _as_mapping(_as_mapping(payload.get("toolCall")).get("args"))
    tool_input = _as_mapping(payload.get("tool_input"))
    for candidate in (
        tool_args.get("CommandLine"),
        tool_input.get("command"),
        tool_input.get("cmd"),
    ):
        if (cmd := _non_empty_str(candidate)) is not None:
            return cmd
    return None


def _strip_quoted_spans(command: str) -> str:
    """Replace single- and double-quoted spans with spaces for redirection checks.

    Args:
        command: Raw shell command string.

    Returns:
        Command text with quoted content masked out so quoted `>` is ignored.
    """
    out: list[str] = []
    idx, n, quote = 0, len(command), ""
    while idx < n:
        ch = command[idx]
        if quote:
            idx, quote = _advance_quote(command, idx, quote)
            out.append(" ")
        elif ch in "'\"":
            quote = ch
            out.append(" ")
            idx += 1
        elif ch == "\\" and idx + 1 < n:
            out.append("  ")
            idx += 2
        else:
            out.append(ch)
            idx += 1
    return "".join(out)


def _advance_quote(command: str, idx: int, quote: str) -> tuple[int, str]:
    """Advance one step inside a quoted shell span.

    Args:
        command: Full shell command string.
        idx: Current index in `command`.
        quote: Active quote delimiter (`'` or `"`).

    Returns:
        Next index and updated active quote delimiter.
    """
    ch = command[idx]
    if quote == '"' and ch == "\\" and idx + 1 < len(command):
        return idx + 2, quote
    if ch == quote:
        return idx + 1, ""
    return idx + 1, quote


def _read_redirect_target(command: str, start: int) -> str:
    """Read the shell word immediately following `>` or `>>` at `start`.

    Args:
        command: Full shell command string.
        start: Index of the character right after `>` or `>>`.

    Returns:
        Unquoted target word, or `""` when none follows.
    """
    tail = command[start:].lstrip(" \t")
    if not tail or tail[0] == "&":
        return ""
    lexer = shlex.shlex(tail, posix=True, punctuation_chars=";|&()<>")
    lexer.whitespace_split = True
    try:
        word = lexer.get_token()
    except ValueError:
        word = tail.split(maxsplit=1)[0]
    return "" if word is None or word in _REDIRECT_DELIMS else word


def has_unquoted_redirection(command: str) -> bool:
    """Tell whether `command` has an unquoted `>` or `>>` to a non-`/dev/` target.

    Args:
        command: Shell command string.

    Returns:
        `True` when an unquoted file output redirection is present.
    """
    masked = _strip_quoted_spans(command)
    for match in re.finditer(r">>?", masked):
        target = _read_redirect_target(command, match.end())
        if target and not target.startswith("/dev/"):
            return True
    return False


def is_python_file_edit(command: str) -> bool:
    """Tell whether `command` runs Python to write or replace files.

    Args:
        command: Single-line flattened shell command string.

    Returns:
        `True` when Python is invoked at a command boundary with file-write code.
    """
    return bool(_PYTHON_CMD_RE.search(command) and _PYTHON_WRITE_RE.search(command))


def is_shell_edit_command(command: str) -> bool:
    """Tell whether a shell command may edit files in the workspace.

    Matches in-place `sed`/`gsed`, `awk`/`gawk`, `perl`, `sd` (excluding preview
    mode), `python` one-liners/heredocs writing files, `tee`/`mv`/`cp`, and
    unquoted file redirections (`>`/`>>`).

    Args:
        command: Raw shell command string.

    Returns:
        `True` when the command should trigger post-edit checks.
    """
    flat = " ".join(command.splitlines())
    if any(pattern.search(flat) for pattern in _SHELL_EDIT_PATTERNS):
        return True
    if _SD_RE.search(flat) and not _SD_PREVIEW_RE.search(flat):
        return True
    return is_python_file_edit(flat) or has_unquoted_redirection(command)


def _split_shell_words(command: str) -> list[str]:
    """Split a shell command into words, falling back to whitespace on syntax error.

    Args:
        command: Raw shell command string.

    Returns:
        List of shell word tokens.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";|&()<>")
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return command.split()


def _inner_quoted_strings(token: str) -> list[str]:
    """Extract embedded single- or double-quoted substrings from one token.

    Args:
        token: Shell word token (for example a `python -c` script body).

    Returns:
        Non-empty inner quoted strings in encounter order.
    """
    return [
        inner
        for single, double in _INNER_QUOTES_RE.findall(token)
        if (inner := single or double)
    ]


def extract_candidate_tokens(command: str) -> tuple[str, ...]:
    """Extract shell words and embedded quoted strings that may name edited files.

    Args:
        command: Raw shell command string.

    Returns:
        Deduplicated candidate path strings in encounter order.
    """
    candidates: list[str] = []
    for token in _split_shell_words(command):
        if token and not token.startswith("-"):
            candidates.append(token)
        candidates.extend(_inner_quoted_strings(token))
    return tuple(dict.fromkeys(candidates))


def resolve_file_repo_root(file_path: Path, repo_root: Path) -> Path:
    """Resolve the nearest git worktree root for `file_path` within `repo_root`.

    Walks upward from `file_path.parent` looking for a `.git` file or
    directory and stops at `repo_root` so paths outside or above it never
    walk past the root project repository.

    Args:
        file_path: Edited file path.
        repo_root: Outer repository root directory.

    Returns:
        Nearest worktree root inside `repo_root`, or `repo_root` as fallback.
    """
    base = repo_root.resolve()
    try:
        current = file_path.resolve().parent
    except OSError:
        return repo_root
    if not current.is_relative_to(base):
        return repo_root
    while current != base:
        if (current / ".git").exists():
            return current
        current = current.parent
    return repo_root


def is_in_repo(path: Path, repo_root: Path) -> bool:
    """Tell whether `path` resolves inside `repo_root`.

    Args:
        path: File path to test.
        repo_root: Repository root directory.

    Returns:
        `True` when `path` is located under `repo_root`.
    """
    try:
        return path.resolve().is_relative_to(repo_root.resolve())
    except OSError:
        return False


def is_checkable_file(path: Path) -> bool:
    """Tell whether `path` is a Python, Markdown, or `.agents/wio/` file.

    Args:
        path: File path to classify.

    Returns:
        `True` when per-file or `wio` checks apply to `path`.
    """
    return path.suffix in _CHECKABLE_SUFFIXES or "/.agents/wio/" in path.as_posix()


def _resolve_repo_candidate(token: str, repo_root: Path) -> str | None:
    """Resolve `token` to an existing checkable repo file path, or `None`.

    Args:
        token: Candidate path token extracted from a shell command.
        repo_root: Repository root directory.

    Returns:
        Absolute path string when `token` names a checkable repo file, else `None`.
    """
    candidate = Path(token) if Path(token).is_absolute() else repo_root / token
    if (
        candidate.is_file()
        and is_checkable_file(candidate)
        and is_in_repo(candidate, repo_root)
    ):
        return str(candidate)
    return None


def _git_changed_checkable_paths(repo_root: Path, runner: Runner) -> tuple[str, ...]:
    """List modified and untracked checkable files via git as a shell-edit fallback.

    Args:
        repo_root: Repository root directory.
        runner: Subprocess runner.

    Returns:
        Deduplicated absolute paths of checkable changed files in `repo_root`.
    """
    if runner(["git", "rev-parse", "--is-inside-work-tree"], repo_root).returncode != 0:
        return ()
    diff = runner(["git", "diff", "--name-only"], repo_root)
    untracked = runner(["git", "ls-files", "--others", "--exclude-standard"], repo_root)
    rel_paths = dict.fromkeys(
        line.strip()
        for line in (*diff.stdout.splitlines(), *untracked.stdout.splitlines())
        if line.strip()
    )
    return tuple(
        str(candidate)
        for rel in rel_paths
        if (candidate := repo_root / rel).is_file() and is_checkable_file(candidate)
    )


def extract_shell_edit_paths(
    payload: Mapping[str, object], repo_root: Path, runner: Runner
) -> tuple[str, ...]:
    """Resolve repo files edited by a shell command payload.

    Args:
        payload: Decoded `PostToolUse` JSON object.
        repo_root: Repository root directory.
        runner: Subprocess runner used for git fallback on globs/dynamic paths.

    Returns:
        Deduplicated absolute paths of existing checkable repo files, or `()`.
    """
    command = extract_shell_command(payload)
    if command is None or not is_shell_edit_command(command):
        return ()
    found = [
        resolved
        for token in extract_candidate_tokens(command)
        if (resolved := _resolve_repo_candidate(token, repo_root)) is not None
    ]
    if found:
        return tuple(dict.fromkeys(found))
    return _git_changed_checkable_paths(repo_root, runner)


def parse_added_line_numbers(diff_text: str) -> frozenset[int]:
    """Parse 1-based added line numbers from a `git diff -U0` unified diff.

    Args:
        diff_text: Output of `git diff -U0 HEAD -- <file>`.

    Returns:
        Set of 1-based line numbers added or modified in the working tree.
    """
    added: set[int] = set()
    for start_str, count_str in _DIFF_HUNK_RE.findall(diff_text):
        start = int(start_str)
        count = 1 if count_str == "" else int(count_str)
        if count > 0:
            added.update(range(start, start + count))
    return frozenset(added)


def _is_matching_suppression(
    token: tokenize.TokenInfo, added_lines: frozenset[int] | None
) -> bool:
    """Tell whether `token` is a targeted lint/type suppression comment.

    Args:
        token: Token produced by `tokenize.generate_tokens`.
        added_lines: Optional 1-based line filter, or `None` for all lines.

    Returns:
        `True` when `token` is a suppression comment on an included line.
    """
    if token.type != tokenize.COMMENT:
        return False
    if added_lines is not None and token.start[0] not in added_lines:
        return False
    return bool(_SUPPRESSION_RE.match(token.string))


def find_suppression_comments(
    source: str, *, added_lines: frozenset[int] | None = None
) -> tuple[str, ...]:
    """Find `# noqa`, `# type: ignore`, or `# pyrefly: ignore` comments in `source`.

    Uses `tokenize` so suppression text inside single- or multi-line string
    literals and docstrings is ignored.

    Args:
        source: Python source text to scan.
        added_lines: Optional 1-based line numbers to restrict scanning to.

    Returns:
        Full source lines containing matching suppression comments.
    """
    source_lines = source.splitlines()
    matched: list[str] = []
    with suppress(tokenize.TokenError):
        matched.extend(
            source_lines[token.start[0] - 1]
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if _is_matching_suppression(token, added_lines)
        )
    return tuple(matched)


def _added_lines_for_file(
    file_path: Path, repo_root: Path, runner: Runner
) -> frozenset[int] | None:
    """Return added line numbers for a git-tracked file, or `None` to scan all lines.

    Args:
        file_path: Python file being checked.
        repo_root: Repository root directory.
        runner: Subprocess runner.

    Returns:
        Added line numbers when `file_path` is tracked against `HEAD`, else `None`.
    """
    if runner(["git", "rev-parse", "--verify", "HEAD"], repo_root).returncode != 0:
        return None
    tracked = runner(
        ["git", "ls-files", "--error-unmatch", "--", str(file_path)], repo_root
    )
    if tracked.returncode != 0:
        return None
    diff = runner(["git", "diff", "-U0", "HEAD", "--", str(file_path)], repo_root)
    return parse_added_line_numbers(diff.stdout)


def check_suppressions(file_path: Path, repo_root: Path, runner: Runner) -> str | None:
    """Check `file_path` for newly introduced lint/type suppression comments.

    Args:
        file_path: Python or stub file to inspect.
        repo_root: Repository root directory.
        runner: Subprocess runner.

    Returns:
        Formatted `[suppression]` diagnostic when new suppressions exist, else `None`.
    """
    try:
        source = file_path.read_text(encoding="utf-8")
    except OSError:
        return None
    added = _added_lines_for_file(file_path, repo_root, runner)
    found = find_suppression_comments(source, added_lines=added)
    if not found:
        return None
    header = (
        f"[suppression] New lint/type suppression comment in {file_path} "
        "(fix the root cause per python.PYT005):"
    )
    return "\n".join((header, *found))


def _resolve_test_file_target(file_path: Path, parts: tuple[str, ...]) -> Path | None:
    """Return `file_path` when it is a fast-runnable test module under `tests/`.

    Args:
        file_path: Edited file path.
        parts: Repo-relative path components.

    Returns:
        `file_path` for non-packaging/non-fixture `test_*.py` files, else `None`.
    """
    if len(parts) < 2 or parts[0] != "tests" or parts[1] in {"packaging", "fixtures"}:
        return None
    return (
        file_path
        if file_path.name.startswith("test_") and file_path.suffix == ".py"
        else None
    )


def _resolve_source_unit_target(
    file_path: Path, parts: tuple[str, ...], repo_root: Path
) -> Path | None:
    """Return the matching `tests/unit/` file for a `src/wio/` module, if present.

    Args:
        file_path: Edited source module path.
        parts: Repo-relative path components.
        repo_root: Repository root directory.

    Returns:
        Matching unit test file when it exists on disk, else `None`.
    """
    if len(parts) < 3 or parts[:2] != ("src", "wio"):
        return None
    if file_path.suffix != ".py" or file_path.name == "__init__.py":
        return None
    sub = Path(*parts[2:-1])
    candidate = repo_root / "tests" / "unit" / sub / f"test_{file_path.name}"
    return candidate if candidate.is_file() else None


def _resolve_script_tooling_target(
    file_path: Path, parts: tuple[str, ...], repo_root: Path
) -> Path | None:
    """Return the matching `tests/tooling/` file for a `scripts/` module, if present.

    Args:
        file_path: Edited script module path.
        parts: Repo-relative path components.
        repo_root: Repository root directory.

    Returns:
        Matching tooling test file when it exists on disk, else `None`.
    """
    if len(parts) < 2 or parts[0] != "scripts":
        return None
    if file_path.suffix != ".py" or file_path.name == "__init__.py":
        return None
    sub = Path(*parts[1:-1])
    candidate = repo_root / "tests" / "tooling" / sub / f"test_{file_path.name}"
    return candidate if candidate.is_file() else None


def resolve_pytest_target(file_path: Path, repo_root: Path) -> Path | None:
    """Resolve a fast single-file `pytest` target for an edited Python file.

    Args:
        file_path: Edited `.py` file inside `repo_root`.
        repo_root: Repository root directory.

    Returns:
        The test file to run, or `None` when no fast single-file target applies.
    """
    try:
        rel = file_path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return None
    return (
        _resolve_test_file_target(file_path, rel.parts)
        or _resolve_source_unit_target(file_path, rel.parts, repo_root)
        or _resolve_script_tooling_target(file_path, rel.parts, repo_root)
    )


def _run_tool_check(
    label: str, args: Sequence[str], repo_root: Path, runner: Runner
) -> str | None:
    """Run one tool check and return a labelled diagnostic on exit code 1.

    Args:
        label: Diagnostic header tag (for example `ruff` or `pytest`).
        args: Command and arguments to execute.
        repo_root: Working directory for the command.
        runner: Subprocess runner.

    Returns:
        Labelled diagnostic string when exit code is 1 with stdout, else `None`.
    """
    result = runner(args, repo_root)
    output = result.stdout.strip()
    if result.returncode == 1 and output:
        return f"[{label}]\n{output}"
    return None


def _tool_prefix(tool: str, file_root: Path, repo_root: Path) -> list[str]:
    """Resolve direct `.venv/bin/<tool>` invocation with `uv run` fallback.

    Args:
        tool: Executable name inside `.venv/bin` (for example `ruff`).
        file_root: Worktree root directory for the edited file.
        repo_root: Outer repository root directory for `.venv` fallback.

    Returns:
        Command prefix using `.venv/bin/<tool>` or `["uv", "run", tool]`.
    """
    roots = (file_root,) if file_root == repo_root else (file_root, repo_root)
    for root in roots:
        candidate = root / ".venv" / "bin" / tool
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return [str(candidate)]
    return ["uv", "run", tool]


def _file_digest(file_path: Path) -> bytes | None:
    """Compute a content digest for `file_path`, or `None` on read error.

    Args:
        file_path: File path to hash.

    Returns:
        BLAKE2b digest bytes, or `None` if reading fails.
    """
    try:
        return hashlib.blake2b(file_path.read_bytes()).digest()
    except OSError:
        return None


def _format_notice(file_path: Path, before: bytes | None) -> str | None:
    """Return a one-line notice when auto-formatting modified `file_path`.

    Args:
        file_path: Formatted file path.
        before: Pre-formatting content digest from `_file_digest`.

    Returns:
        `[formatted]` notice line when file contents changed, else `None`.
    """
    if before is None or (after := _file_digest(file_path)) is None:
        return None
    if before != after:
        return f"[formatted] {file_path} was reformatted — re-read before editing"
    return None


def _run_concurrent_checks(tasks: Sequence[partial[str | None]]) -> list[str]:
    """Execute independent read-only check callables concurrently in order.

    Args:
        tasks: Zero-argument check callables returning an optional diagnostic.

    Returns:
        Non-empty diagnostics in the same order as `tasks`.
    """
    if not tasks:
        return []
    with ThreadPoolExecutor(max_workers=min(len(tasks), 5)) as executor:
        futures = [executor.submit(task) for task in tasks]
        return [msg for future in futures if (msg := future.result()) is not None]


def _python_check_commands(
    file_path: Path,
    file_root: Path,
    repo_root: Path,
    *,
    include_ruff: bool = True,
) -> list[tuple[str, Sequence[str]]]:
    """Build the ordered per-file check commands for an edited Python or stub file.

    Args:
        file_path: Edited `.py` or `.pyi` file.
        file_root: Worktree root directory for `file_path`.
        repo_root: Outer repository root directory.
        include_ruff: Whether to include a follow-up `ruff check` pass.

    Returns:
        `(label, argv)` pairs for `ruff`, `complexipy`, `pyrefly`, and `pytest`.
    """
    target = str(file_path)
    pyrefly_cmd = [*_tool_prefix("pyrefly", file_root, repo_root), "check"]
    pyproject = file_root / "pyproject.toml"
    if pyproject.is_file():
        pyrefly_cmd.extend(["--config", str(pyproject)])
    pyrefly_cmd.extend(["--output-format", "min-text", "--color", "never", target])

    checks: list[tuple[str, Sequence[str]]] = []
    if include_ruff:
        checks.append(
            (
                "ruff",
                [
                    *_tool_prefix("ruff", file_root, repo_root),
                    "check",
                    "--force-exclude",
                    "--output-format",
                    "concise",
                    target,
                ],
            )
        )
    checks.extend(
        [
            (
                "complexipy",
                [
                    *_tool_prefix("complexipy", file_root, repo_root),
                    "-f",
                    "--plain",
                    "--color",
                    "no",
                    target,
                ],
            ),
            ("pyrefly", pyrefly_cmd),
        ]
    )
    test_target = (
        resolve_pytest_target(file_path, file_root)
        if file_path.suffix == ".py"
        else None
    )
    if test_target is not None:
        checks.append(
            (
                "pytest",
                [
                    *_tool_prefix("pytest", file_root, repo_root),
                    "-q",
                    "--no-header",
                    "--tb=line",
                    str(test_target),
                ],
            )
        )
    return checks


def check_python_file(
    file_path: Path, file_root: Path, repo_root: Path, runner: Runner
) -> list[str]:
    """Auto-format and run fast per-file checks on an edited Python or stub file.

    Args:
        file_path: Existing `.py` or `.pyi` file inside `repo_root`.
        file_root: Worktree root directory for `file_path`.
        repo_root: Outer repository root directory.
        runner: Subprocess runner.

    Returns:
        Diagnostics reported by formatting, suppression, ruff, complexipy,
        pyrefly, and pytest.
    """
    target = str(file_path)
    ruff = _tool_prefix("ruff", file_root, repo_root)
    before = _file_digest(file_path)
    fix_result = runner(
        [*ruff, "check", "--force-exclude", "--fix", "--quiet", target], file_root
    )
    runner([*ruff, "format", "--force-exclude", "--quiet", target], file_root)
    formatted = _format_notice(file_path, before)
    commands = _python_check_commands(
        file_path, file_root, repo_root, include_ruff=fix_result.returncode != 0
    )
    tasks = [
        partial(check_suppressions, file_path, file_root, runner),
        *(
            partial(_run_tool_check, label, cmd, file_root, runner)
            for label, cmd in commands
        ),
    ]
    diagnostics = _run_concurrent_checks(tasks)
    return [formatted, *diagnostics] if formatted is not None else diagnostics


def check_markdown_file(
    file_path: Path, file_root: Path, repo_root: Path, runner: Runner
) -> list[str]:
    """Auto-fix and check an edited Markdown file with a single `rumdl` pass.

    Args:
        file_path: Existing `.md` file inside `repo_root`.
        file_root: Worktree root directory for `file_path`.
        repo_root: Outer repository root directory.
        runner: Subprocess runner.

    Returns:
        Formatting notice and remaining unfixable `rumdl` diagnostics, if any.
    """
    target = str(file_path)
    rumdl = _tool_prefix("rumdl", file_root, repo_root)
    before = _file_digest(file_path)
    msg = _run_tool_check(
        "rumdl",
        [*rumdl, "check", "--fix", "--output-format", "concise", target],
        file_root,
        runner,
    )
    formatted = _format_notice(file_path, before)
    return [item for item in (formatted, msg) if item is not None]


def _wio_topic_for_path(raw_path: str) -> str | None:
    """Map an edited file path to its matching `wio check` topic.

    Args:
        raw_path: Normalized path string.

    Returns:
        Topic name (`config`, `rules`, `templates`, `contracts`), or `None`.
    """
    if raw_path.endswith("/.agents/wio/config.toml"):
        return "config"
    if "/.agents/wio/rules/" in raw_path and raw_path.endswith((".md", ".toml")):
        return "rules"
    if "/.agents/wio/templates/" in raw_path and raw_path.endswith(".md"):
        return "templates"
    if "/.agents/wio/works/" in raw_path and raw_path.endswith(".md"):
        return "contracts"
    return None


def wio_check_topics(paths: Sequence[str]) -> tuple[str, ...]:
    """Collect matching `wio check` topics in canonical order.

    Args:
        paths: Normalized edited file path strings.

    Returns:
        Unique matching topics ordered as config, rules, templates, contracts.
    """
    matched = {topic for p in paths if (topic := _wio_topic_for_path(p)) is not None}
    return tuple(topic for topic in _WIO_TOPIC_ORDER if topic in matched)


def run_wio_check(
    topics: Sequence[str], check_root: Path, repo_root: Path, runner: Runner
) -> str | None:
    """Run `wio check <topics...>` in `check_root` and return output on exit code 1.

    Args:
        topics: Canonical check topics (`config`, `rules`, `templates`,
            `contracts`).
        check_root: Resolved worktree root directory for the check.
        repo_root: Outer repository root directory for `.venv` fallback.
        runner: Subprocess runner.

    Returns:
        Trimmed stdout diagnostic when exit code is 1, else `None`.
    """
    wio = _tool_prefix("wio", check_root, repo_root)
    result = runner([*wio, "check", *topics], check_root)
    return result.stdout.rstrip("\n") if result.returncode == 1 else None


def _normalize_path(raw: str, mode: Mode, repo_root: Path) -> str:
    """Resolve relative paths against `repo_root` when running in Codex mode.

    Args:
        raw: Path extracted from the tool payload.
        mode: Active harness mode.
        repo_root: Repository root directory.

    Returns:
        Normalized path string.
    """
    if mode == "codex" and not Path(raw).is_absolute():
        return str(repo_root / raw)
    return raw


def _wio_check_targets(
    paths: Sequence[str], repo_root: Path
) -> tuple[tuple[Path, tuple[str, ...]], ...]:
    """Group unique `wio` check topics by each path's resolved worktree root.

    Args:
        paths: Normalized edited file path strings.
        repo_root: Outer repository root directory.

    Returns:
        Unique `(check_root, topics)` pairs ordered by root with `topics` in
        canonical order (`config`, `rules`, `templates`, `contracts`).
    """
    by_root: dict[Path, set[str]] = {}
    for raw in paths:
        if (topic := _wio_topic_for_path(raw)) is not None:
            root = resolve_file_repo_root(Path(raw), repo_root)
            by_root.setdefault(root, set()).add(topic)
    return tuple(
        (root, tuple(topic for topic in _WIO_TOPIC_ORDER if topic in topics))
        for root, topics in by_root.items()
    )


def _check_edited_file(path: Path, repo_root: Path, runner: Runner) -> list[str]:
    """Dispatch per-file checks for an existing repo-local file by suffix.

    Args:
        path: Candidate edited file path.
        repo_root: Outer repository root directory.
        runner: Subprocess runner.

    Returns:
        Per-file diagnostics, or an empty list when skipped or clean.
    """
    if not (path.is_file() and is_in_repo(path, repo_root)):
        return []
    file_root = resolve_file_repo_root(path, repo_root)
    match path.suffix:
        case ".py" | ".pyi":
            return check_python_file(path, file_root, repo_root, runner)
        case ".md":
            return check_markdown_file(path, file_root, repo_root, runner)
        case _:
            return []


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
    raw_paths = extract_edit_paths(payload) or extract_shell_edit_paths(
        payload, repo_root, runner
    )
    normalized = tuple(_normalize_path(p, mode, repo_root) for p in raw_paths)
    errors = [
        msg
        for raw in normalized
        for msg in _check_edited_file(Path(raw), repo_root, runner)
    ]
    errors.extend(
        msg
        for check_root, topics in _wio_check_targets(normalized, repo_root)
        if (msg := run_wio_check(topics, check_root, repo_root, runner)) is not None
    )
    return format_response(mode, errors)


def _resolve_repo_root(mode: Mode, payload: Mapping[str, object]) -> Path:
    """Determine the repository working directory for the current hook run.

    Args:
        mode: Harness mode.
        payload: Decoded `PostToolUse` JSON payload.

    Returns:
        Resolved repository root directory.
    """
    if mode == "antigravity":
        hook_cwd = _non_empty_str(payload.get("cwd"))
        if hook_cwd is not None and Path(hook_cwd).is_dir():
            return Path(hook_cwd).resolve()
        return Path.cwd().parent.resolve()
    return Path.cwd().resolve()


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
    repo_root = _resolve_repo_root(mode, payload)
    code, out, err = process_payload(mode, payload, repo_root)
    if out:
        sys.stdout.write(out)
    if err:
        sys.stderr.write(err)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
