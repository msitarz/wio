# SPDX-License-Identifier: Apache-2.0
"""Tests of the shared post-edit hook entrypoint, launcher, and harness configs."""

import json
import stat
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.tooling.hooks import (
    POST_EDIT_SCRIPT,
    ROOT,
    check_was_called,
    run_hook_payload,
)
from tests.tooling.post_edit.fakes import DIAGNOSTIC

if TYPE_CHECKING:
    from tests.sandbox import Sandbox

LAUNCHER = ROOT / "scripts" / "post-edit-hook.sh"


def _antigravity_command() -> str:
    data = json.loads((ROOT / ".agents" / "hooks.json").read_text())
    entries = data["wio-post-edit"]["PostToolUse"]
    assert len(entries) == 1
    hooks = entries[0]["hooks"]
    assert len(hooks) == 1
    return str(hooks[0]["command"])


def _codex_command() -> str:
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
