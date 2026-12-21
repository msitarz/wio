# SPDX-License-Identifier: Apache-2.0
"""What the tests of the hooks that run a `wio` check share.

A hook is run as the harness runs it, with the edited file's JSON on standard
input, and a fake `uv` stands for the check: it prints what it is told and exits
as it is told, and refuses any other command line. It leaves a marker when it
is run with the right one, so a hook that is silent can be told from one that
never called the check.
"""

import json
import os
import shlex
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
POST_EDIT_SCRIPT = ROOT / "scripts" / "post_edit_hook.py"
"""The shared post-edit hook script used by Claude Code, Codex, and Antigravity."""
POST_EDIT_CHECKS = ROOT / "scripts" / "post_edit" / "checks.py"
"""The `wio` and per-file check module invoked by `POST_EDIT_SCRIPT`."""
FAKE_UV = """#!/bin/sh
# A stand-in for `uv run wio <check>`: prints a message, exits as told.
[ "$*" = "run wio $FAKE_CHECK" ] || exit 70
: > "$FAKE_CHECK_CALLED"
printf '%s\\n' "$FAKE_CHECK_OUTPUT"
exit "$FAKE_CHECK_EXIT"
"""
FORWARDING_UV = """#!/bin/sh
# A stand-in for `uv run wio ...` that runs the `wio` command given in WIO_COMMAND.
[ "$1 $2" = "run wio" ] || exit 70
shift 2
if [ -n "${WIO_UV_OFFLINE:-}" ]; then
  export UV_OFFLINE="$WIO_UV_OFFLINE"
fi
eval "exec $WIO_COMMAND \\"\\$@\\""
"""
CALLED = "check-called"
"""The name of the marker that the fake `uv` leaves in the directory it is in."""


def check_was_called(tmp_path: Path) -> bool:
    """Tell whether the fake `uv` was run with the check's command line.

    Args:
        tmp_path: The directory that was given to `run_hook`.

    Returns:
        Whether the hook called the check, whatever it did with the result.
    """
    return (tmp_path / CALLED).exists()


def assert_additional_context(code: int, out: str, err: str, expected: str) -> None:
    """Assert a non-blocking `PostToolUse` JSON response carrying `expected`.

    Args:
        code: Hook exit code.
        out: Hook standard output.
        err: Hook standard error.
        expected: Expected `hookSpecificOutput.additionalContext` text.
    """
    assert (code, err) == (0, "")
    assert json.loads(out) == {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": expected,
        }
    }


def find_hook(check: str) -> dict[str, object]:
    """Find the `PostToolUse` hook of `.claude/settings.json` that runs a check.

    Args:
        check: The check's command line, such as `uv run wio config check`.

    Returns:
        The one hook whose script runs it, after asserting that it is the only
        one and that it runs after `Edit`, `Write`, `MultiEdit` and `Bash`.
    """
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    found = [
        (entry["matcher"], hook)
        for entry in settings["hooks"]["PostToolUse"]
        for hook in entry["hooks"]
        if "./scripts/post-edit-hook.sh claude" in hook["command"]
    ]
    assert len(found) == 1
    matcher, hook = found[0]
    assert set(matcher.split("|")) == {"Edit", "Write", "MultiEdit", "Bash"}
    topic = check.removeprefix("uv run wio ").removesuffix(" check")
    script = POST_EDIT_CHECKS.read_text()
    assert f'"{topic}"' in script
    assert "def run_wio_check(" in script
    return hook


def _resolve_command(command: str, cwd: Path | None) -> str:
    """Resolve a repo-relative `./scripts/` or `../scripts/` command.

    Args:
        command: The shell command from a hook configuration.
        cwd: The working directory for the subprocess, or `None` for the repo root.

    Returns:
        The command with `./scripts/` or `../scripts/` anchored to `ROOT` when
        `cwd` is elsewhere.
    """
    scripts = shlex.quote(str(ROOT / "scripts"))
    if cwd != ROOT and command.startswith("./scripts/"):
        return f"{scripts}/{command.removeprefix('./scripts/')}"
    if cwd != ROOT / ".agents" and command.startswith("../scripts/"):
        return f"{scripts}/{command.removeprefix('../scripts/')}"
    return command


def run_hook_payload(
    command: str,
    tmp_path: Path,
    payload: dict[str, object],
    *,
    check: str,
    exit_code: int,
    output: str,
    wio: str | None = None,
    cwd: Path | None = None,
) -> tuple[int, str, str]:
    """Run a hook command with a JSON payload and a fake `uv` for the check.

    With `wio`, the fake `uv` runs that `wio` command instead of printing what it
    is told, so the hook runs the real check, and the hook gets the environment of
    the tests, because `uv` needs it to find the Python that the wheel requires and
    exits 1, as a failed check does, when it cannot.

    Args:
        command: The shell command of the hook to execute.
        tmp_path: A directory for the fake `uv`.
        payload: The JSON object passed to the hook on standard input.
        check: What the fake `uv` accepts after `uv run wio`, such as `config check`.
        exit_code: The exit code of the fake check.
        output: The line that the fake check prints on standard output.
        wio: A shell command that runs `wio`, such as one that runs a built wheel,
            or `None` for the fake check.
        cwd: The directory the hook runs in, or `None` for the current one.

    Returns:
        The exit code, standard output and standard error of the hook.
    """
    uv = tmp_path / "uv"
    uv.write_text(FAKE_UV if wio is None else FORWARDING_UV)
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    python_dir = Path(sys.executable).parent
    real = wio is not None
    path = os.environ["PATH"] if real else f"{python_dir}:/usr/bin:/bin"
    env = {
        **(os.environ if real else {}),
        "PATH": f"{tmp_path}:{path}",
        "FAKE_CHECK": check,
        "FAKE_CHECK_EXIT": str(exit_code),
        "FAKE_CHECK_OUTPUT": output,
        "FAKE_CHECK_CALLED": str(tmp_path / CALLED),
        **(
            {
                "WIO_COMMAND": wio,
                "UV_OFFLINE": os.environ.get("UV_OFFLINE") or "0",
                **_uv_cache(),
            }
            if wio is not None
            else {}
        ),
    }
    effective_cwd = cwd
    if effective_cwd is None:
        effective_cwd = tmp_path / "work"
        effective_cwd.mkdir(exist_ok=True)
    done = subprocess.run(
        ["/bin/sh", "-c", _resolve_command(command, effective_cwd)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=effective_cwd,
    )
    return done.returncode, done.stdout, done.stderr


def run_hook(
    hook: dict[str, object],
    tmp_path: Path,
    file_path: str,
    *,
    check: str,
    exit_code: int,
    output: str,
    wio: str | None = None,
    cwd: Path | None = None,
) -> tuple[int, str, str]:
    """Run a Claude hook via `run_hook_payload` with a `file_path` edit payload.

    Args:
        hook: The hook entry returned by `find_hook`.
        tmp_path: Directory for the fake `uv`.
        file_path: Edited file path placed in `tool_input.file_path`.
        check: Expected `uv run wio <check>` subcommand.
        exit_code: Fake check exit status.
        output: Fake check stdout line.
        wio: Optional real `wio` command (see `run_hook_payload`).
        cwd: Optional working directory (see `run_hook_payload`).

    Returns:
        The exit code, standard output and standard error of the hook.
    """
    return run_hook_payload(
        str(hook["command"]),
        tmp_path,
        {"tool_input": {"file_path": file_path}},
        check=check,
        exit_code=exit_code,
        output=output,
        wio=wio,
        cwd=cwd,
    )


def _uv_cache() -> dict[str, str]:
    """Name the cache of `uv`, so a run under another home does not fetch again.

    Returns:
        `UV_CACHE_DIR` set to the cache of the user running the tests.
    """
    done = subprocess.run(
        ["uv", "cache", "dir"], capture_output=True, text=True, check=True
    )
    return {"UV_CACHE_DIR": done.stdout.strip()}


def run_prek(
    tmp_path: Path, files: dict[str, str], hook: str, *, wio: str | None = None
) -> tuple[int, str]:
    """Run one hook of `prek.toml` on the staged files of a new repository.

    The repository is a new git repository under `tmp_path/repo` that holds
    `files`, all staged, and a `prek.toml` that is a copy of this repository's with
    only its `repo = "local"` section: selecting one hook does not keep `prek` from
    preparing the other repositories, and the remote ones need the network. `prek`
    gets a home of its own under `tmp_path`, outside the repository, so it touches
    no cache of the user's and `git add` finds no embedded repository. `prek` is
    the one that is installed beside this interpreter, `Path(sys.executable).parent
    / "prek"`, because it is not on the `PATH`, and a shim in front of the `PATH`
    stands for `uv`: for `uv run wio` it runs the `wio` installed beside this
    interpreter, so the hook runs the real check without a project to resolve.

    Args:
        tmp_path: A directory for the repository, the shim and the home of `prek`.
        files: The files to stage, by path relative to the repository's root,
            which include the config and the templates that the check needs.
        hook: The id of the hook, such as `wio-contracts`.
        wio: A shell command that runs `wio`, which the shim runs instead of the
            `wio` beside this interpreter, such as one that runs a built wheel.

    Returns:
        The exit code of `prek`, which is not 0 when the hook fails, and its output,
        standard output and standard error together. The caller skips when `git`
        or `prek` is missing.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    prek_toml = (ROOT / "prek.toml").read_text()
    local = prek_toml[prek_toml.index('[[repos]]\nrepo = "local"') :]
    (repo / "prek.toml").write_text(local)
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    bin_dir = Path(sys.executable).parent
    shim_dir = tmp_path / "shim"
    shim_dir.mkdir()
    shim = shim_dir / "uv"
    shim.write_text(FORWARDING_UV)
    shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
    env = {
        **os.environ,
        "PATH": f"{shim_dir}:{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "PREK_HOME": str(tmp_path / "prek-home"),
        "NO_COLOR": "1",
        "WIO_COMMAND": wio or shlex.quote(str(bin_dir / "wio")),
        **(
            {}
            if wio is None
            else {
                "WIO_UV_OFFLINE": os.environ.get("UV_OFFLINE") or "0",
                **_uv_cache(),
            }
        ),
    }
    (tmp_path / "home").mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
    done = subprocess.run(
        [str(bin_dir / "prek"), "run", hook],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr
