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

    # Then it matches Antigravity CLI and IDE edit tools and invokes the script
    assert {
        "edit_file",
        "write_file",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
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

    # Then it matches `apply_patch` and edit aliases and invokes the script
    assert {"apply_patch", "Edit", "Write"} <= matcher_tools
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
