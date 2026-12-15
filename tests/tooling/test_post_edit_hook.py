# SPDX-License-Identifier: Apache-2.0
"""Tests of the shared post-edit hook script and harness hook configurations."""

import json
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from tests.tooling.hooks import (
    NEEDS_JQ,
    POST_EDIT_SCRIPT,
    ROOT,
    check_was_called,
    run_hook_payload,
)

DIAGNOSTIC = "error: .agents/wio/rules/docs/DOC001.md: bad rule"
NEEDS_GIT = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
RECORDING_UV = """#!/bin/sh
printf '%s\\n' "$*" >> "$UV_LOG"
case "$*" in
  "run ruff check --force-exclude --output-format concise "*)
    if [ "${FAIL_RUFF:-0}" = "1" ]; then
      printf 'bad.py:1:1: E501 Line too long\\n'
      exit 1
    fi
    exit 0
    ;;
  "run complexipy -f --plain --color no "*)
    if [ "${FAIL_COMPLEXIPY:-0}" = "1" ]; then
      printf 'bad.py fn 9\\n'
      exit 1
    fi
    exit 0
    ;;
  "run pyrefly check "*)
    if [ "${FAIL_PYREFLY:-0}" = "1" ]; then
      printf 'ERROR bad.py:1:1: type mismatch [bad-return]\\n'
      exit 1
    fi
    exit 0
    ;;
  "run pytest -q --no-header --tb=line "*)
    if [ "${FAIL_PYTEST:-0}" = "1" ]; then
      printf 'FAILED tests/unit/test_mod.py::test_x - AssertionError\\n'
      exit 1
    fi
    exit 0
    ;;
  "run rumdl check --output-format concise "*)
    if [ "${FAIL_RUMDL:-0}" = "1" ]; then
      printf 'doc.md:3:1: [MD001] Expected heading level 2\\n'
      exit 1
    fi
    exit 0
    ;;
esac
exit 0
"""


def _run_script(
    tmp_path: Path,
    mode: str,
    payload: dict[str, object],
    *,
    cwd: Path,
    extra_env: dict[str, str] | None = None,
) -> tuple[int, str, str, list[str]]:
    """Run `post-edit-hook.sh` with a recording fake `uv` shim.

    Args:
        tmp_path: Directory for the shim binary and invocation log.
        mode: Harness mode (`claude`, `codex`, or `antigravity`).
        payload: JSON payload written to the script's standard input.
        cwd: Working directory for the script subprocess.
        extra_env: Optional failure-toggle environment variables for the shim.

    Returns:
        Exit code, stdout, stderr, and recorded `uv` argument lines.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uv = bin_dir / "uv"
    uv.write_text(RECORDING_UV)
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / "uv.log"
    jq_dir = Path(shutil.which("jq") or "/usr/bin/jq").parent
    git_dir = Path(shutil.which("git") or "/usr/bin/git").parent
    env = {
        "PATH": f"{bin_dir}:{jq_dir}:{git_dir}:/usr/bin:/bin",
        "UV_LOG": str(log),
        **(extra_env or {}),
    }
    done = subprocess.run(
        [str(POST_EDIT_SCRIPT), mode],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=cwd,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return done.returncode, done.stdout, done.stderr, calls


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


def test_post_edit_script_is_executable_with_shebang() -> None:
    """The shared hook script is executable and begins with a POSIX shebang."""
    # Given the shared post-edit hook script
    mode = POST_EDIT_SCRIPT.stat().st_mode
    first_line = POST_EDIT_SCRIPT.read_text().splitlines()[0]

    # When its permissions and header are checked
    is_executable = bool(mode & stat.S_IXUSR)

    # Then it is executable and starts with `#!/bin/sh`
    assert is_executable
    assert first_line == "#!/bin/sh"


def test_antigravity_hooks_config_wires_edit_tools_to_shared_script() -> None:
    """`.agents/hooks.json` wires Antigravity edit tools to the shared script."""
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


def test_codex_hooks_config_wires_patch_and_edit_tools_to_shared_script() -> None:
    """`.codex/hooks.json` matches Codex edit tools and calls the shared script."""
    # Given `.codex/hooks.json`
    data = json.loads((ROOT / ".codex" / "hooks.json").read_text())

    # When its `PostToolUse` entry is read
    [entry] = data["hooks"]["PostToolUse"]
    matcher_tools = set(entry["matcher"].split("|"))
    command = _codex_command()

    # Then it matches `apply_patch`, edit aliases, and `Bash` and invokes the script
    assert {"apply_patch", "Edit", "Write", "Bash"} <= matcher_tools
    assert command == "./scripts/post-edit-hook.sh codex"


@NEEDS_JQ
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
    # Given the Antigravity hook command and a failing `wio rules check`
    command = _antigravity_command()

    # When the hook runs from `.agents/` with an edit of a rule file
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="rules check",
        exit_code=1,
        output=DIAGNOSTIC,
        cwd=ROOT / ".agents",
    )

    # Then it exits 0 with `overwriteResult` carrying the diagnostic and empty stderr
    assert code == 0
    assert err == ""
    assert check_was_called(tmp_path)
    result = json.loads(out)
    assert DIAGNOSTIC in result["overwriteResult"]


@NEEDS_JQ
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

    # When the hook runs from `.agents/`
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="rules check",
        exit_code=check_exit,
        output=DIAGNOSTIC,
        cwd=ROOT / ".agents",
    )

    # Then it exits 0 with `{}` and empty stderr
    assert (code, json.loads(out), err) == (0, {}, "")
    assert check_was_called(tmp_path) is expect_called


@NEEDS_JQ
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
    # Given the Codex hook command and a failing `wio rules check`
    command = _codex_command()

    # When the hook runs with a Codex `apply_patch` payload
    code, out, err = run_hook_payload(
        command,
        tmp_path,
        payload,
        check="rules check",
        exit_code=1,
        output=DIAGNOSTIC,
    )

    # Then it calls `wio rules check`, prints the diagnostic to stderr, and exits 2
    assert check_was_called(tmp_path)
    assert (code, out, err) == (2, "", f"{DIAGNOSTIC}\n")


@NEEDS_JQ
@pytest.mark.slow
def test_post_edit_script_defaults_uv_to_offline_no_sync(tmp_path: Path) -> None:
    """The script exports `UV_NO_SYNC=1` and `UV_OFFLINE=1` before calling `uv`."""
    # Given a fake `uv` that records the uv environment flags it receives
    recorded = tmp_path / "env.txt"
    uv = tmp_path / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        f'printf "%s %s\\n" "$UV_NO_SYNC" "$UV_OFFLINE" > "{recorded}"\n'
        "exit 0\n"
    )
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    jq_dir = Path(shutil.which("jq") or "/usr/bin/jq").parent
    env = {"PATH": f"{tmp_path}:{jq_dir}:/usr/bin:/bin"}
    payload = json.dumps({"tool_input": {"file_path": "/work/.agents/wio/config.toml"}})

    # When the script runs without `UV_NO_SYNC` or `UV_OFFLINE` preset
    done = subprocess.run(
        [str(POST_EDIT_SCRIPT), "claude"],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )

    # Then it exits 0 and invokes `uv` with both offline/no-sync defaults enabled
    assert done.returncode == 0
    assert recorded.read_text().strip() == "1 1"


@NEEDS_JQ
@pytest.mark.slow
def test_python_edit_runs_per_file_checks_and_targeted_pytest(tmp_path: Path) -> None:
    """Editing a repo module runs ruff, complexipy, pyrefly, and matching unit tests."""
    # Given a repo with a module and matching unit test whose checks fail
    repo = tmp_path / "repo"
    mod = repo / "src" / "wio" / "demo" / "mod.py"
    unit = repo / "tests" / "unit" / "demo" / "test_mod.py"
    mod.parent.mkdir(parents=True)
    unit.parent.mkdir(parents=True)
    mod.write_text("x = 1\n")
    unit.write_text("def test_ok() -> None:\n    assert True\n")
    (repo / "pyproject.toml").write_text("[project]\nname = 'demo'\n")

    # When the hook runs in Claude mode for an edit to the module
    code, out, err, calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"file_path": str(mod)}},
        cwd=repo,
        extra_env={
            "FAIL_RUFF": "1",
            "FAIL_COMPLEXIPY": "1",
            "FAIL_PYREFLY": "1",
            "FAIL_PYTEST": "1",
        },
    )

    # Then it exits 2, reports all four diagnostics, and targeted the matching unit test
    assert code == 2
    assert out == ""
    assert "[ruff]" in err
    assert "[complexipy]" in err
    assert "[pyrefly]" in err
    assert "[pytest]" in err
    assert any(
        c.startswith("run pytest -q --no-header --tb=line ") and str(unit) in c
        for c in calls
    )


@NEEDS_JQ
@pytest.mark.slow
def test_markdown_edit_reports_remaining_rumdl_diagnostics(tmp_path: Path) -> None:
    """Editing a Markdown file inside the repo surfaces unfixable `rumdl` errors."""
    # Given a Markdown file inside the repository and a failing `rumdl check`
    repo = tmp_path / "repo"
    repo.mkdir()
    doc = repo / "notes.md"
    doc.write_text("# Title\n\n### Skipped\n")

    # When the hook runs in Antigravity mode
    code, out, err, _calls = _run_script(
        tmp_path,
        "antigravity",
        {"cwd": str(repo), "toolCall": {"args": {"Path": str(doc)}}},
        cwd=repo,
        extra_env={"FAIL_RUMDL": "1"},
    )

    # Then Antigravity exits 0 with the `rumdl` diagnostic in `overwriteResult`
    assert (code, err) == (0, "")
    result = json.loads(out)
    assert "[rumdl]" in result["overwriteResult"]
    assert "MD001" in result["overwriteResult"]


@NEEDS_JQ
@pytest.mark.slow
def test_file_outside_repo_skips_per_file_checks(tmp_path: Path) -> None:
    """Files outside the repository root are not formatted or checked."""
    # Given a Python file outside the repository directory
    repo = tmp_path / "repo"
    outside = tmp_path / "outside"
    repo.mkdir()
    outside.mkdir()
    external = outside / "scratch.py"
    external.write_text("x = 1  # noqa: F401\n")

    # When the hook runs for that external file
    code, out, err, calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"file_path": str(external)}},
        cwd=repo,
        extra_env={"FAIL_RUFF": "1"},
    )

    # Then it exits silently without invoking any linter or suppression check
    assert (code, out, err, calls) == (0, "", "", [])


@NEEDS_JQ
@pytest.mark.slow
@pytest.mark.parametrize(
    "line",
    [
        "x = 1  # noqa: F401\n",
        "x = 1  # type: ignore[assignment]\n",
        "x = 1  # pyrefly: ignore [bad-return]\n",
    ],
    ids=["noqa", "type-ignore", "pyrefly-ignore"],
)
def test_new_suppression_comment_is_reported(tmp_path: Path, line: str) -> None:
    """New `# noqa`, `# type: ignore`, and `# pyrefly: ignore` comments are flagged."""
    # Given a new Python file inside the repo with a suppression comment
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "sample.py"
    target.write_text(line)

    # When the hook runs on that file
    code, out, err, _calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"file_path": str(target)}},
        cwd=repo,
    )

    # Then it reports the new suppression citing `python.PYT005`
    assert code == 2
    assert out == ""
    assert "[suppression]" in err
    assert "python.PYT005" in err


@NEEDS_JQ
@NEEDS_GIT
@pytest.mark.slow
def test_preexisting_suppression_and_string_literal_are_not_flagged(
    tmp_path: Path,
) -> None:
    """Committed suppressions and quoted strings do not trigger suppression warnings."""
    # Given a git-tracked Python file with a committed suppression in HEAD
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "tracked.py"
    target.write_text("a = 1  # noqa: F401\n")
    git_cfg = [
        "git",
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "commit.gpgsign=false",
    ]
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "tracked.py"], cwd=repo, check=True)
    subprocess.run([*git_cfg, "commit", "-qm", "init"], cwd=repo, check=True)

    # When a new line with a quoted string containing a suppression phrase is added
    target.write_text('a = 1  # noqa: F401\nmsg = "ignore # noqa: F401 in string"\n')
    code, out, err, _calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"file_path": str(target)}},
        cwd=repo,
    )

    # Then no suppression diagnostic is reported
    assert (code, out, err) == (0, "", "")


@NEEDS_JQ
@pytest.mark.slow
@pytest.mark.parametrize(
    ("mode", "payload_key"),
    [
        ("claude", "bash"),
        ("antigravity", "run_command"),
    ],
    ids=["claude-bash-sed", "antigravity-run-command-sed"],
)
def test_inplace_sed_shell_edit_runs_checks_and_suppression_guard(
    tmp_path: Path, mode: str, payload_key: str
) -> None:
    """In-place `sed` shell edits trigger per-file checks and suppression guard."""
    # Given a repo file modified with an in-place `sed` command adding a suppression
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / "edited.py"
    target.write_text("x = 1  # noqa: F401\n")
    cmd = f"sed -i '' 's/x = 1/x = 1  # noqa: F401/' {target.name}"
    payload: dict[str, object] = (
        {"tool_input": {"command": cmd}}
        if payload_key == "bash"
        else {"cwd": str(repo), "toolCall": {"args": {"CommandLine": cmd}}}
    )

    # When the hook runs on the shell-tool payload
    code, out, err, calls = _run_script(
        tmp_path, mode, payload, cwd=repo, extra_env={"FAIL_RUFF": "1"}
    )

    # Then both the suppression guard and per-file lint diagnostics are reported
    assert any(c.startswith("run ruff check ") for c in calls)
    if mode == "claude":
        assert code == 2
        assert "[suppression]" in err
        assert "[ruff]" in err
    else:
        assert (code, err) == (0, "")
        report = json.loads(out)["overwriteResult"]
        assert "[suppression]" in report
        assert "[ruff]" in report


@NEEDS_JQ
@pytest.mark.slow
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
    tmp_path: Path, command: str
) -> None:
    """Shell file-editing commands trigger per-file checks and suppression guard."""
    # Given a repo file modified by a shell editing command adding a suppression
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "edited.py").write_text("x = 1  # noqa: F401\n")

    # When the hook runs on that shell command in Claude mode
    code, out, err, calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"command": command}},
        cwd=repo,
        extra_env={"FAIL_RUFF": "1"},
    )

    # Then both the suppression guard and per-file lint diagnostics are reported
    assert code == 2
    assert out == ""
    assert "[suppression]" in err
    assert "[ruff]" in err
    assert any(c.startswith("run ruff check ") for c in calls)


@NEEDS_JQ
@NEEDS_GIT
@pytest.mark.slow
def test_python_c_dynamic_path_falls_back_to_git_modified_files(
    tmp_path: Path,
) -> None:
    """A `python -c` edit with a constructed path still checks git-changed files."""
    # Given a git repo where `python3 -c` wrote `sub/edited.py` via joined parts
    repo = tmp_path / "repo"
    target = repo / "sub" / "edited.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1  # noqa: F401\n")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    cmd = (
        "python3 -c 'from pathlib import Path; "
        '(Path("sub") / "edited.py").write_text("x = 1\\n")\''
    )

    # When the hook runs on that shell command in Antigravity mode
    code, out, err, calls = _run_script(
        tmp_path,
        "antigravity",
        {"cwd": str(repo), "toolCall": {"args": {"CommandLine": cmd}}},
        cwd=repo,
        extra_env={"FAIL_RUFF": "1"},
    )

    # Then the git fallback discovers `sub/edited.py` and reports diagnostics
    assert (code, err) == (0, "")
    report = json.loads(out)["overwriteResult"]
    assert "[suppression]" in report
    assert "[ruff]" in report
    assert any(c.startswith("run ruff check ") and "sub/edited.py" in c for c in calls)


@NEEDS_JQ
@pytest.mark.slow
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
def test_non_edit_shell_commands_exit_silently_without_invoking_uv(
    tmp_path: Path, command: str
) -> None:
    """Non-edit shell commands short-circuit without invoking `uv`."""
    # Given a repo with a Python file and a non-edit shell command payload
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "sample.py").write_text("x = 1  # noqa: F401\n")

    # When the hook runs in Antigravity mode on that command
    code, out, err, calls = _run_script(
        tmp_path,
        "antigravity",
        {"cwd": str(repo), "toolCall": {"args": {"CommandLine": command}}},
        cwd=repo,
        extra_env={"FAIL_RUFF": "1"},
    )

    # Then it returns `{}` with empty stderr and never calls `uv`
    assert (code, json.loads(out), err, calls) == (0, {}, "", [])


@NEEDS_JQ
@pytest.mark.slow
def test_editing_unit_test_file_runs_targeted_pytest_on_that_file(
    tmp_path: Path,
) -> None:
    """Editing a non-packaging test file runs targeted `pytest` on that file."""
    # Given a unit test file inside the repository and a failing `pytest` run
    repo = tmp_path / "repo"
    unit = repo / "tests" / "unit" / "test_demo.py"
    unit.parent.mkdir(parents=True)
    unit.write_text("def test_demo() -> None:\n    assert False\n")

    # When the hook runs on that test file
    code, out, err, calls = _run_script(
        tmp_path,
        "claude",
        {"tool_input": {"file_path": str(unit)}},
        cwd=repo,
        extra_env={"FAIL_PYTEST": "1"},
    )

    # Then it exits 2 with `[pytest]` diagnostics targeting the edited test file
    assert code == 2
    assert out == ""
    assert "[pytest]" in err
    assert any(
        c.startswith("run pytest -q --no-header --tb=line ") and str(unit) in c
        for c in calls
    )
