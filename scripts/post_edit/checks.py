# SPDX-License-Identifier: Apache-2.0
"""Per-file formatting, lint, suppression, pytest, and `wio check` runners."""

import hashlib
import io
import os
import re
import tokenize
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from scripts.post_edit.payload import is_in_repo, resolve_file_repo_root

if TYPE_CHECKING:
    from collections.abc import Sequence

    from scripts.post_edit.runner import Runner

_DIFF_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
_SUPPRESSION_RE = re.compile(
    r"^#[ \t]*(?:noqa|type:[ \t]*ignore|pyrefly:[ \t]*ignore)(?:[^A-Za-z0-9_-]|$)"
)
_WIO_TOPIC_ORDER = ("config", "rules", "templates", "contracts")
_WARNING_PREFIXES = ("warning: ", "note: ")


@dataclass(frozen=True)
class WioCheckFinding:
    """Result of a `wio check` run with blocking or non-blocking severity.

    Attributes:
        severity: `"error"` for exit code 1, or `"warning"` for exit code 0
            `warning:` / `note:` lines.
        output: Trimmed diagnostic text to surface to the agent.
    """

    severity: Literal["error", "warning"]
    output: str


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
    diff = runner(
        ["git", "diff", "-U0", "--no-ext-diff", "HEAD", "--", str(file_path)],
        repo_root,
    )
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


def _extract_non_blocking_diagnostics(stdout: str) -> str | None:
    """Return `warning:` and `note:` lines from an exit-0 `wio check` run.

    Args:
        stdout: Standard output of `wio check`.

    Returns:
        Matching diagnostic lines joined by newlines, or `None` when absent.
    """
    lines = [line for line in stdout.splitlines() if line.startswith(_WARNING_PREFIXES)]
    return "\n".join(lines) if lines else None


def run_wio_check(
    topics: Sequence[str], check_root: Path, repo_root: Path, runner: Runner
) -> WioCheckFinding | None:
    """Run `wio check <topics...>` and classify error or warning diagnostics.

    Exit code 1 returns the full trimmed stdout as an `"error"` finding. Exit
    code 0 returns only `warning:` and `note:` lines as a `"warning"` finding
    so clean pass banners are ignored. Any other exit code returns `None`.

    Args:
        topics: Canonical check topics (`config`, `rules`, `templates`,
            `contracts`).
        check_root: Resolved worktree root directory for the check.
        repo_root: Outer repository root directory for `.venv` fallback.
        runner: Subprocess runner.

    Returns:
        A `WioCheckFinding` for errors or warnings, else `None`.
    """
    wio = _tool_prefix("wio", check_root, repo_root)
    result = runner([*wio, "check", *topics], check_root)
    match result.returncode:
        case 1:
            return WioCheckFinding("error", result.stdout.rstrip("\n"))
        case 0:
            warnings = _extract_non_blocking_diagnostics(result.stdout)
            return WioCheckFinding("warning", warnings) if warnings else None
        case _:
            return None


def wio_check_targets(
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


def check_edited_file(path: Path, repo_root: Path, runner: Runner) -> list[str]:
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
