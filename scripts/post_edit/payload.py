# SPDX-License-Identifier: Apache-2.0
"""Harness `PostToolUse` payload parsing and shell-edit path discovery."""

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from scripts.post_edit.runner import Mode, Runner

_PATCH_FILE_RE = re.compile(r"\*\*\* (?:Add|Update) File: ([^\r\n]+)")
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
_REDIRECT_DELIMS = frozenset(" \t\r\n;|&()<>")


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
    import shlex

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
    import shlex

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
    diff = runner(["git", "diff", "--name-only", "--no-ext-diff"], repo_root)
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


def normalize_path(raw: str, mode: Mode, repo_root: Path) -> str:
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


def resolve_repo_root(mode: Mode, payload: Mapping[str, object]) -> Path:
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
