# SPDX-License-Identifier: Apache-2.0
"""Tests of per-file lint, suppression, pytest, and `wio check` execution."""

import json
import stat
from typing import TYPE_CHECKING

import pytest

from scripts.post_edit.cli import process_payload
from scripts.post_edit.runner import CommandResult
from tests.support import enter, git
from tests.tooling.post_edit.fakes import DIAGNOSTIC, NEEDS_GIT, FakeRunner

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from scripts.post_edit.runner import Mode
    from tests.sandbox import Sandbox


def test_python_edit_runs_per_file_checks_and_targeted_pytest(
    sandbox: Sandbox,
) -> None:
    """Editing a repo module runs ruff, complexipy, pyrefly, and matching unit tests."""
    # Given a repo with a module and matching unit test whose checks fail
    mod = sandbox.root / "src" / "wio" / "demo" / "mod.py"
    unit = sandbox.root / "tests" / "unit" / "demo" / "test_mod.py"
    mod.parent.mkdir(parents=True)
    unit.parent.mkdir(parents=True)
    mod.write_text("x = 1\n")
    unit.write_text("def test_ok() -> None:\n    assert True\n")
    (sandbox.root / "pyproject.toml").write_text("[project]\nname = 'demo'\n")
    runner = FakeRunner(failing=frozenset({"ruff", "complexipy", "pyrefly", "pytest"}))

    # When the hook checks an edit of the module in Claude mode
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(mod)}}, sandbox.root, runner
    )

    # Then it exits 2, reports all four diagnostics, and targeted the matching unit test
    assert code == 2
    assert out == ""
    assert "[ruff]" in err
    assert "[complexipy]" in err
    assert "[pyrefly]" in err
    assert "[pytest]" in err
    assert any(
        c[:5] == ["uv", "run", "pytest", "-q", "--no-header"] and str(unit) in c
        for c in runner.calls
    )


@pytest.mark.parametrize(
    ("edited_rel", "expected_test_rel"),
    [
        ("tests/unit/test_demo.py", "tests/unit/test_demo.py"),
        ("scripts/demo_tool.py", "tests/tooling/test_demo_tool.py"),
    ],
    ids=["unit-test-file", "script-module-to-tooling-test"],
)
def test_editing_python_file_runs_matching_targeted_pytest(
    sandbox: Sandbox, edited_rel: str, expected_test_rel: str
) -> None:
    """Editing a test file or `scripts/` module targets its matching test file."""
    # Given the edited file and its matching test file with a failing `pytest`
    edited = sandbox.root / edited_rel
    target_test = sandbox.root / expected_test_rel
    edited.parent.mkdir(parents=True, exist_ok=True)
    target_test.parent.mkdir(parents=True, exist_ok=True)
    edited.write_text("x = 1\n")
    target_test.write_text("def test_demo() -> None:\n    assert False\n")
    runner = FakeRunner(failing=frozenset({"pytest"}))

    # When the hook checks an edit of that file
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(edited)}}, sandbox.root, runner
    )

    # Then it exits 2 with `[pytest]` diagnostics targeting the expected test file
    assert code == 2
    assert out == ""
    assert "[pytest]" in err
    assert any(
        c[:3] == ["uv", "run", "pytest"] and str(target_test) in c for c in runner.calls
    )


def test_markdown_edit_reports_remaining_rumdl_diagnostics(sandbox: Sandbox) -> None:
    """Editing a Markdown file inside the repo surfaces unfixable `rumdl` errors."""
    # Given a Markdown file inside the repository and a failing `rumdl` check
    doc = sandbox.root / "notes.md"
    doc.write_text("# Title\n\n### Skipped\n")
    runner = FakeRunner(failing=frozenset({"rumdl"}))

    # When the hook checks the edited Markdown file in Antigravity mode
    code, out, err = process_payload(
        "antigravity", {"toolCall": {"args": {"Path": str(doc)}}}, sandbox.root, runner
    )
    result = json.loads(out)

    # Then Antigravity exits 0 with the `rumdl` diagnostic in `overwriteResult`
    assert (code, err) == (0, "")
    assert "[rumdl]" in result["overwriteResult"]
    assert "MD001" in result["overwriteResult"]


def test_file_outside_repo_skips_per_file_checks(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    """Files outside the repository root are not formatted or checked."""
    # Given a Python file outside the repository directory
    outside = tmp_path / "outside"
    outside.mkdir()
    external = outside / "scratch.py"
    external.write_text("x = 1  # noqa: F401\n")
    runner = FakeRunner(failing=frozenset({"ruff"}))

    # When the hook receives an edit for that external file
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(external)}}, sandbox.root, runner
    )

    # Then it exits silently without invoking any linter or suppression check
    assert (code, out, err, runner.calls) == (0, "", "", [])


@pytest.mark.parametrize(
    "line",
    [
        "x = 1  # noqa: F401\n",
        "x = 1  # type: ignore[assignment]\n",
        "x = 1  # pyrefly: ignore [bad-return]\n",
    ],
    ids=["noqa", "type-ignore", "pyrefly-ignore"],
)
def test_new_suppression_comment_is_reported(sandbox: Sandbox, line: str) -> None:
    """New `# noqa`, `# type: ignore`, and `# pyrefly: ignore` comments are flagged."""
    # Given a new Python file inside the repo with a suppression comment
    target = sandbox.root / "sample.py"
    target.write_text(line)
    runner = FakeRunner()

    # When the hook checks the edited file
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(target)}}, sandbox.root, runner
    )

    # Then it reports the new suppression citing `python.PYT005`
    assert code == 2
    assert out == ""
    assert "[suppression]" in err
    assert "python.PYT005" in err


def test_preexisting_suppression_and_multiline_strings_are_not_flagged(
    sandbox: Sandbox,
) -> None:
    """Committed suppressions and string literals do not trigger warnings."""
    # Given a tracked file with a committed suppression on line 1 and added lines 2-5
    target = sandbox.root / "tracked.py"
    target.write_text(
        "a = 1  # noqa: F401\n"
        'msg = "ignore # noqa: F401 in string"\n'
        'doc = """\n'
        "    # type: ignore[misc]\n"
        '"""\n'
    )
    runner = FakeRunner(
        in_git=True,
        tracked=True,
        git_file_diff="@@ -1,0 +2,4 @@\n+msg = ...\n",
    )

    # When the hook checks that tracked file
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(target)}}, sandbox.root, runner
    )

    # Then neither the committed suppression nor quoted strings are flagged
    assert (code, out, err) == (0, "", "")


@NEEDS_GIT
@pytest.mark.slow
def test_real_git_suppression_guard_checks_only_added_lines(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Against real `git`, suppression detection ignores committed lines."""
    # Given a git repository in the sandbox with a committed suppression on line 1
    git(sandbox, "init", "-q", check=True)
    target = sandbox.root / "tracked.py"
    target.write_text("a = 1  # noqa: F401\n")
    git(sandbox, "add", "tracked.py", check=True)
    git(sandbox, "commit", "-qm", "init", check=True)
    enter(sandbox, monkeypatch)
    runner = FakeRunner(real_git=True)
    payload: dict[str, object] = {"tool_input": {"file_path": str(target)}}

    # When a multiline docstring with `# type: ignore` is added, and then a real
    # `# pyrefly: ignore` comment is appended, and the hook checks each edit
    target.write_text('a = 1  # noqa: F401\ndoc = """\n    # type: ignore[misc]\n"""\n')
    clean_result = process_payload("claude", payload, sandbox.root, runner)
    target.write_text(
        'a = 1  # noqa: F401\ndoc = """\n    # type: ignore[misc]\n"""\n'
        "b = 2  # pyrefly: ignore [bad-return]\n"
    )
    flagged_code, flagged_out, flagged_err = process_payload(
        "claude", payload, sandbox.root, runner
    )

    # Then only the newly added real suppression comment fails the hook
    assert clean_result == (0, "", "")
    assert (flagged_code, flagged_out) == (2, "")
    assert "b = 2  # pyrefly: ignore [bad-return]" in flagged_err
    assert "a = 1  # noqa: F401" not in flagged_err


def test_worktree_edit_uses_worktree_root_for_checks_tests_and_wio(
    sandbox: Sandbox,
) -> None:
    """Edits inside `.claude/worktrees/<name>` run checks against that worktree."""
    # Given a main repo root and a nested git worktree with module, unit test,
    # pyproject.toml, and wio config
    worktree = sandbox.root / ".claude" / "worktrees" / "feat"
    mod = worktree / "src" / "wio" / "demo" / "mod.py"
    unit = worktree / "tests" / "unit" / "demo" / "test_mod.py"
    cfg = worktree / ".agents" / "wio" / "config.toml"
    mod.parent.mkdir(parents=True)
    unit.parent.mkdir(parents=True)
    cfg.parent.mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: /tmp/feat\n")
    (worktree / "pyproject.toml").write_text("[project]\nname = 'demo'\n")
    mod.write_text("x = 1  # noqa: F401\n")
    unit.write_text("def test_ok() -> None:\n    assert True\n")
    cfg.write_text("[works]\n")
    inner = FakeRunner(failing=frozenset({"pytest", "wio"}), in_git=True, tracked=True)
    recorded_cwds: list[Path] = []

    def runner(args: Sequence[str], cwd: Path) -> CommandResult:
        recorded_cwds.append(cwd)
        return inner(args, cwd)

    # When checking both the worktree Python file and worktree wio config from main root
    code, _, err = process_payload(
        "claude",
        {"tool_input": {"operations": [{"path": str(mod)}, {"path": str(cfg)}]}},
        sandbox.root,
        runner,
    )

    # Then committed suppression is not flagged, pytest targets worktree unit test,
    # pyrefly uses worktree pyproject, and all commands run with cwd == worktree
    resolved_wt = worktree.resolve()
    assert code == 2
    assert "[suppression]" not in err
    assert "[pytest]" in err
    assert DIAGNOSTIC in err
    assert recorded_cwds
    assert all(cwd == resolved_wt for cwd in recorded_cwds)
    assert any(
        args[:3] == ["uv", "run", "pytest"] and str(unit) in args
        for args in inner.calls
    )
    assert any(
        args[:3] == ["uv", "run", "pyrefly"]
        and str(worktree / "pyproject.toml") in args
        for args in inner.calls
    )


def test_clean_ruff_fix_skips_second_ruff_check_and_reports_reformat(
    sandbox: Sandbox,
) -> None:
    """Clean `ruff --fix` skips the second check, and disk edits emit `[formatted]`."""
    # Given a repo `.py` file and `.md` file that auto-formatters rewrite on disk
    py_file = sandbox.root / "mod.py"
    md_file = sandbox.root / "doc.md"
    py_file.write_text("x=1\n")
    md_file.write_text("# Title  \n")
    calls: list[list[str]] = []

    def runner(args: Sequence[str], _cwd: Path) -> CommandResult:
        calls.append(list(args))
        if args[:4] == ["uv", "run", "ruff", "format"]:
            py_file.write_text("x = 1\n")
        if args[:4] == ["uv", "run", "rumdl", "check"]:
            md_file.write_text("# Title\n")
        return CommandResult(0, "", "")

    # When both files are processed
    code, _, err = process_payload(
        "claude",
        {
            "tool_input": {
                "operations": [{"path": str(py_file)}, {"path": str(md_file)}]
            }
        },
        sandbox.root,
        runner,
    )

    # Then second ruff check is skipped, rumdl runs once, and `[formatted]` is emitted
    assert code == 2
    assert f"[formatted] {py_file} was reformatted" in err
    assert f"[formatted] {md_file} was reformatted" in err
    assert not any(
        c[:4] == ["uv", "run", "ruff", "check"] and "--output-format" in c
        for c in calls
    )
    assert sum(1 for c in calls if c[:3] == ["uv", "run", "rumdl"]) == 1


def test_prefers_venv_binaries_over_uv_run(sandbox: Sandbox) -> None:
    """Direct `.venv/bin/<tool>` binaries are preferred over `uv run`."""
    # Given a repo with executable `.venv/bin/{ruff,complexipy,pyrefly,rumdl}`
    venv_bin = sandbox.root / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    for tool in ("ruff", "complexipy", "pyrefly", "rumdl"):
        exe = venv_bin / tool
        exe.write_text("#!/bin/sh\nexit 0\n")
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    py_file = sandbox.root / "mod.py"
    md_file = sandbox.root / "doc.md"
    py_file.write_text("x = 1\n")
    md_file.write_text("# Title\n")
    calls: list[list[str]] = []

    def runner(args: Sequence[str], _cwd: Path) -> CommandResult:
        calls.append(list(args))
        return CommandResult(0, "", "")

    # When checking the Python and Markdown files
    code, out, err = process_payload(
        "claude",
        {
            "tool_input": {
                "operations": [{"path": str(py_file)}, {"path": str(md_file)}]
            }
        },
        sandbox.root,
        runner,
    )

    # Then all lint tools run directly via `.venv/bin/<tool>` instead of `uv run`
    assert (code, out, err) == (0, "", "")
    assert any(c[0] == str(venv_bin / "ruff") for c in calls)
    assert any(c[0] == str(venv_bin / "complexipy") for c in calls)
    assert any(c[0] == str(venv_bin / "pyrefly") for c in calls)
    assert any(c[0] == str(venv_bin / "rumdl") for c in calls)
    assert not any(c[0] == "uv" for c in calls)


def test_multi_topic_edit_batches_one_wio_check_per_root(sandbox: Sandbox) -> None:
    """Multi-topic edits run one `wio check <topics...>` per root."""
    # Given edits to config and rules in the main root, plus templates and
    # contracts in a nested worktree with `.venv/bin/wio`
    cfg = sandbox.root / ".agents" / "wio" / "config.toml"
    rule = sandbox.root / ".agents" / "wio" / "rules" / "docs" / "DOC001.md"
    cfg.parent.mkdir(parents=True)
    rule.parent.mkdir(parents=True)
    cfg.write_text("[works]\n")
    rule.write_text("# Rule\n")

    worktree = sandbox.root / ".claude" / "worktrees" / "wt"
    venv_wio = worktree / ".venv" / "bin" / "wio"
    tmpl = worktree / ".agents" / "wio" / "templates" / "a.md"
    work = worktree / ".agents" / "wio" / "works" / "demo" / "README.md"
    venv_wio.parent.mkdir(parents=True)
    tmpl.parent.mkdir(parents=True)
    work.parent.mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: /tmp/wt\n")
    venv_wio.write_text("#!/bin/sh\nexit 0\n")
    venv_wio.chmod(venv_wio.stat().st_mode | stat.S_IXUSR)
    tmpl.write_text("# Template\n")
    work.write_text("# Work\n")

    wio_calls: list[tuple[list[str], Path]] = []

    def runner(args: Sequence[str], cwd: Path) -> CommandResult:
        if "check" in args and (
            args[0] == str(venv_wio) or args[:3] == ["uv", "run", "wio"]
        ):
            wio_calls.append((list(args), cwd))
            return CommandResult(1, DIAGNOSTIC + "\n", "")
        return CommandResult(0, "", "")

    # When the hook processes edits across all four files in one payload
    code, _, err = process_payload(
        "claude",
        {
            "tool_input": {
                "operations": [
                    {"path": str(rule)},
                    {"path": str(cfg)},
                    {"path": str(work)},
                    {"path": str(tmpl)},
                ]
            }
        },
        sandbox.root,
        runner,
    )

    # Then one `wio check` call runs per root with topics in canonical order
    assert code == 2
    assert DIAGNOSTIC in err
    assert wio_calls == [
        (["uv", "run", "wio", "check", "config", "rules"], sandbox.root),
        ([str(venv_wio), "check", "templates", "contracts"], worktree.resolve()),
    ]


@pytest.mark.parametrize("mode", ["claude", "codex"])
def test_wio_check_warnings_emit_additional_context_without_blocking(
    sandbox: Sandbox, mode: Mode
) -> None:
    """Exit-0 `warning:`/`note:` output is returned as non-blocking JSON context."""
    # Given a config edit whose `wio check` exits 0 with a warning and a note
    cfg = sandbox.root / ".agents" / "wio" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("[works]\n")
    wio_output = (
        "warning: works.old: deprecated key\nnote: works.new: prefer the newer key\n"
    )

    def runner(args: Sequence[str], _cwd: Path) -> CommandResult:
        if args[:4] == ["uv", "run", "wio", "check"]:
            return CommandResult(0, wio_output, "")
        return CommandResult(0, "", "")

    # When the hook runs in Claude or Codex mode
    code, out, err = process_payload(
        mode,
        {"tool_input": {"file_path": str(cfg)}},
        sandbox.root,
        runner,
    )
    payload = json.loads(out)

    # Then it exits 0 with empty stderr and `hookSpecificOutput.additionalContext`
    assert (code, err) == (0, "")
    assert payload == {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": wio_output.rstrip("\n"),
        }
    }


def test_wio_check_warnings_use_warning_header_in_antigravity_mode(
    sandbox: Sandbox,
) -> None:
    """Antigravity mode surfaces exit-0 `wio check` warnings via `overwriteResult`."""
    # Given a config edit whose `wio check` exits 0 with a warning
    cfg = sandbox.root / ".agents" / "wio" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("[works]\n")
    warning = "warning: works.old: deprecated key"

    def runner(args: Sequence[str], _cwd: Path) -> CommandResult:
        if args[:4] == ["uv", "run", "wio", "check"]:
            return CommandResult(0, f"{warning}\n", "")
        return CommandResult(0, "", "")

    # When the hook runs in Antigravity mode
    code, out, err = process_payload(
        "antigravity",
        {"toolCall": {"args": {"Path": str(cfg)}}},
        sandbox.root,
        runner,
    )
    result = json.loads(out)

    # Then it exits 0 with `overwriteResult` naming the warning without error wording
    assert (code, err) == (0, "")
    assert result["overwriteResult"] == (
        f"File saved; post-edit checks reported warnings:\n{warning}"
    )


def test_wio_check_clean_pass_banner_remains_silent(sandbox: Sandbox) -> None:
    """An exit-0 `wio check` pass banner without warnings produces no output."""
    # Given a config edit whose `wio check` exits 0 with the pass banner
    cfg = sandbox.root / ".agents" / "wio" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("[works]\n")

    def runner(args: Sequence[str], _cwd: Path) -> CommandResult:
        if args[:4] == ["uv", "run", "wio", "check"]:
            return CommandResult(0, "All checks pass.\n", "")
        return CommandResult(0, "", "")

    # When the hook runs in Claude mode
    code, out, err = process_payload(
        "claude", {"tool_input": {"file_path": str(cfg)}}, sandbox.root, runner
    )

    # Then it exits 0 silently
    assert (code, out, err) == (0, "", "")


def test_wio_check_warnings_and_errors_both_surface_with_error_precedence(
    sandbox: Sandbox,
) -> None:
    """When errors and warnings occur together, Claude/Codex still exit 2 with both."""
    # Given a config edit with a warning in the main root and an error in a worktree
    cfg = sandbox.root / ".agents" / "wio" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("[works]\n")
    worktree = sandbox.root / ".claude" / "worktrees" / "wt"
    wt_cfg = worktree / ".agents" / "wio" / "config.toml"
    wt_cfg.parent.mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: /tmp/wt\n")
    wt_cfg.write_text("[works]\n")
    warning = "warning: works.old: deprecated key"

    def runner(args: Sequence[str], cwd: Path) -> CommandResult:
        if args[:4] == ["uv", "run", "wio", "check"]:
            if cwd == sandbox.root:
                return CommandResult(0, f"{warning}\n", "")
            return CommandResult(1, f"{DIAGNOSTIC}\n", "")
        return CommandResult(0, "", "")

    # When the hook processes both edits in Claude mode
    code, out, err = process_payload(
        "claude",
        {"tool_input": {"operations": [{"path": str(cfg)}, {"path": str(wt_cfg)}]}},
        sandbox.root,
        runner,
    )

    # Then it exits 2 with empty stdout and both error and warning on stderr
    assert (code, out) == (2, "")
    assert DIAGNOSTIC in err
    assert warning in err
