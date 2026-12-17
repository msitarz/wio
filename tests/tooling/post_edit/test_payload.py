# SPDX-License-Identifier: Apache-2.0
"""Tests of harness payload parsing, shell-edit detection, and repo-root resolution."""

import json
from typing import TYPE_CHECKING

import pytest

from scripts.post_edit.cli import process_payload
from scripts.post_edit.payload import resolve_file_repo_root
from tests.support import enter, git
from tests.tooling.post_edit.fakes import NEEDS_GIT, FakeRunner

if TYPE_CHECKING:
    from pathlib import Path

    from tests.sandbox import Sandbox


@pytest.mark.parametrize(
    "command",
    [
        "sed -i '' 's/x = 1/x = 1/' edited.py",
        "gsed -i 's/x = 1/x = 1/' edited.py",
        "awk -i inplace '{print}' edited.py",
        "gawk -i inplace '{print}' edited.py",
        "perl -pi -e 's/x = 1/x = 1/' edited.py",
        "sd 'x = 1' 'x = 1' edited.py",
        'python -c \'from pathlib import Path; Path("edited.py").write_text("x")\'',
        "python3 -c \"open('edited.py', 'w').write('x')\"",
        (
            "uv run --no-sync python -c "
            '\'from pathlib import Path; Path("edited.py").write_text("x")\''
        ),
        (
            "python3 - <<'EOF'\n"
            'from pathlib import Path\nPath("edited.py").write_text("x")\nEOF'
        ),
        "echo 'x = 1' | tee edited.py",
        "cat <<'EOF' > edited.py\nx = 1\nEOF",
        "sed 's/a/b/' edited.py > tmp.py && mv tmp.py edited.py",
        "cp other.py edited.py",
    ],
    ids=[
        "sed-inplace-bsd",
        "gsed-inplace",
        "awk-inplace",
        "gawk-inplace",
        "perl-inplace",
        "sd-inplace",
        "python-c-write-text",
        "python3-c-open-write",
        "uv-run-python-c",
        "python3-heredoc",
        "tee",
        "heredoc-redirect",
        "redirect-and-mv",
        "cp",
    ],
)
def test_shell_edit_commands_run_checks_and_suppression_guard(
    sandbox: Sandbox, command: str
) -> None:
    """Shell file-editing commands trigger per-file checks and suppression guard."""
    # Given a repo file modified by a shell editing command adding a suppression
    (sandbox.root / "edited.py").write_text("x = 1  # noqa: F401\n")
    runner = FakeRunner(failing=frozenset({"ruff"}))

    # When the hook checks that shell command in Claude mode
    code, out, err = process_payload(
        "claude", {"tool_input": {"command": command}}, sandbox.root, runner
    )

    # Then both the suppression guard and per-file lint diagnostics are reported
    assert code == 2
    assert out == ""
    assert "[suppression]" in err
    assert "[ruff]" in err
    assert any(c[:3] == ["uv", "run", "ruff"] for c in runner.calls)


def test_python_c_dynamic_path_falls_back_to_git_modified_files(
    sandbox: Sandbox,
) -> None:
    """A `python -c` edit with a constructed path still checks git-changed files."""
    # Given a git repo where `python3 -c` wrote `sub/edited.py` via joined parts
    target = sandbox.root / "sub" / "edited.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1  # noqa: F401\n")
    cmd = (
        "python3 -c 'from pathlib import Path; "
        '(Path("sub") / "edited.py").write_text("x = 1\\n")\''
    )
    runner = FakeRunner(
        failing=frozenset({"ruff"}),
        in_git=True,
        git_untracked="sub/edited.py\n",
    )

    # When the hook checks that shell command in Antigravity mode
    code, out, err = process_payload(
        "antigravity",
        {"toolCall": {"args": {"CommandLine": cmd}}},
        sandbox.root,
        runner,
    )
    report = json.loads(out)["overwriteResult"]

    # Then the git fallback discovers `sub/edited.py` and reports diagnostics
    assert (code, err) == (0, "")
    assert "[suppression]" in report
    assert "[ruff]" in report
    assert any(
        c[:3] == ["uv", "run", "ruff"] and "sub/edited.py" in c[-1]
        for c in runner.calls
    )


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "sed -n '1,5p' sample.py",
        "gsed 's/a/b/' sample.py",
        "awk '{print $1}' sample.py",
        "gawk -F: '{print $1}' sample.py",
        "perl -e 'print 1'",
        "sd --preview 'a' 'b' sample.py",
        "python3 -c 'print(1 + 1)'",
        "python3 -c 'from pathlib import Path; print(Path(\"sample.py\").read_text())'",
        "pytest -q sample.py 2>&1",
        "uv run ruff check sample.py >/dev/null 2>&1",
        'git commit -m "chore: catch sed -i and python -c write_text > foo"',
        'rg "a -> b" sample.py',
    ],
    ids=[
        "git-status",
        "read-only-sed",
        "read-only-gsed",
        "read-only-awk",
        "read-only-gawk",
        "read-only-perl",
        "sd-preview",
        "python3-c-print",
        "python3-c-read-text",
        "fd-redirect-2-to-1",
        "dev-null-redirect",
        "sed-and-python-in-commit-message",
        "quoted-arrow-in-rg",
    ],
)
def test_non_edit_shell_commands_exit_silently_without_invoking_tools(
    sandbox: Sandbox, command: str
) -> None:
    """Non-edit shell commands short-circuit without invoking any tool."""
    # Given a repo with a Python file and a non-edit shell command payload
    (sandbox.root / "sample.py").write_text("x = 1  # noqa: F401\n")
    runner = FakeRunner(failing=frozenset({"ruff"}))

    # When the hook checks that non-edit command in Antigravity mode
    code, out, err = process_payload(
        "antigravity",
        {"toolCall": {"args": {"CommandLine": command}}},
        sandbox.root,
        runner,
    )
    parsed = json.loads(out)

    # Then it returns `{}` with empty stderr and invokes no tools
    assert (code, parsed, err, runner.calls) == (0, {}, "", [])


@NEEDS_GIT
@pytest.mark.slow
def test_real_git_shell_edit_fallback_discovers_modified_and_untracked_files(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Against real `git`, dynamic shell edits fall back to modified and new files."""
    # Given a sandboxed git repo with a modified tracked file and an untracked file
    git(sandbox, "init", "-q", check=True)
    tracked = sandbox.root / "mod.py"
    tracked.write_text("x = 1\n")
    git(sandbox, "add", "mod.py", check=True)
    git(sandbox, "commit", "-qm", "init", check=True)
    tracked.write_text("x = 2\n")
    created = sandbox.root / "sub" / "new.py"
    created.parent.mkdir()
    created.write_text("y = 3\n")
    enter(sandbox, monkeypatch)
    runner = FakeRunner(failing=frozenset({"ruff"}), real_git=True)
    cmd = (
        "python3 -c 'from pathlib import Path; "
        '(Path("sub") / "new.py").write_text("y = 3\\n")\''
    )

    # When the hook checks the dynamic shell edit against real `git`
    code, out, err = process_payload(
        "claude", {"tool_input": {"command": cmd}}, sandbox.root, runner
    )
    checked_files = {
        c[-1]
        for c in runner.calls
        if c[:4] == ["uv", "run", "ruff", "check"] and "--output-format" in c
    }

    # Then both the modified tracked file and untracked file are checked
    assert (code, out) == (2, "")
    assert "[ruff]" in err
    assert checked_files == {str(tracked), str(created)}


def test_resolve_file_repo_root_stops_at_repo_root(tmp_path: Path) -> None:
    """Worktree walk stops at `repo_root` and never escapes to outer `.git` dirs."""
    # Given an outer directory containing `.git`, a nested `repo_root` without `.git`,
    # and an edited file inside `repo_root` as well as a worktree inside `repo_root`
    outer = tmp_path / "outer"
    (outer / ".git").mkdir(parents=True)
    repo_root = outer / "project"
    plain_file = repo_root / "src" / "mod.py"
    plain_file.parent.mkdir(parents=True)
    plain_file.write_text("x = 1\n")
    worktree = repo_root / ".claude" / "worktrees" / "wt1"
    wt_file = worktree / "src" / "mod.py"
    wt_file.parent.mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: /tmp/wt1\n")
    wt_file.write_text("x = 1\n")

    # When resolving worktree roots for both files and for an external path
    outside_file = tmp_path / "other" / "x.py"
    plain_resolved = resolve_file_repo_root(plain_file, repo_root)
    wt_resolved = resolve_file_repo_root(wt_file, repo_root)
    outside_resolved = resolve_file_repo_root(outside_file, repo_root)

    # Then plain and external paths stay at `repo_root`, while the worktree resolves
    assert plain_resolved == repo_root
    assert wt_resolved == worktree.resolve()
    assert outside_resolved == repo_root
