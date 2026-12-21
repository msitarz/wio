# SPDX-License-Identifier: Apache-2.0
"""Tests of the hooks that run `wio templates check` and of the workflow's account."""

import re
import tomllib
from typing import TYPE_CHECKING

import pytest

from tests.tooling.hooks import (
    ROOT,
    assert_additional_context,
    check_was_called,
    find_hook,
    run_hook,
)

if TYPE_CHECKING:
    from pathlib import Path

CHECK = "uv run wio templates check"
TEMPLATES = "/work/.agents/wio/templates"
DIAGNOSTIC = "error: .agents/wio/templates/feature.leaf.md: unknown key `x`"


def _run_hook(
    tmp_path: Path, file_path: str, check_exit: int, output: str = DIAGNOSTIC
) -> tuple[int, str, str]:
    """Run the command of the hook with a fake `uv` that stands for the check.

    Args:
        tmp_path: A directory for the fake `uv`.
        file_path: The path the hook's JSON names as the edited file, absolute as
            the harness gives it.
        check_exit: The exit code of the fake check.
        output: The line that the fake check prints on standard output.

    Returns:
        The exit code, standard output and standard error of the hook.
    """
    return run_hook(
        find_hook(CHECK),
        tmp_path,
        file_path,
        check="check templates",
        exit_code=check_exit,
        output=output,
    )


@pytest.mark.slow
@pytest.mark.parametrize(
    "file_path",
    [f"{TEMPLATES}/feature.leaf.md", f"{TEMPLATES}/sub/other.md"],
    ids=["in the directory", "in a subdirectory"],
)
def test_the_hook_returns_the_errors_of_an_edit_of_a_template(
    tmp_path: Path, file_path: str
) -> None:
    """AC-1: the command of the hook exits 2 with the diagnostics on stderr."""
    # Given the hook's command, a fake `uv` that stands for a check that fails
    # (the template has an unknown key), and the `PostToolUse` input for an edit
    # of a template, in the directory and in a subdirectory

    # When the command runs with that input
    code, out, err = _run_hook(tmp_path, file_path, check_exit=1)

    # Then it exits 2 with the diagnostics on standard error and nothing on
    # standard output
    assert (code, out, err) == (2, "", f"{DIAGNOSTIC}\n")


@pytest.mark.slow
@pytest.mark.parametrize(
    "file_path",
    [
        "/work/src/wio/cli/x.py",
        "/work/.agents/wio/config.toml",
        f"{TEMPLATES}/notes.txt",
    ],
    ids=["source", "config", "not Markdown"],
)
def test_the_hook_is_silent_when_the_edit_is_not_a_template(
    tmp_path: Path, file_path: str
) -> None:
    """AC-2: a file that is not a template prints nothing, whatever the check says."""
    # Given the hook's command and a fake `uv` for a check that fails

    # When the command receives the input for an edit of that file
    code, out, err = _run_hook(tmp_path, file_path, check_exit=1)

    # Then it exits 0 with no output, and never ran the check
    assert (code, out, err) == (0, "", "")
    assert not check_was_called(tmp_path)


@pytest.mark.slow
def test_the_hook_is_silent_for_a_check_that_passes(tmp_path: Path) -> None:
    """AC-2: a passing check with no warnings prints nothing."""
    # Given the hook's command and a fake `uv` for a check that exits 0 with the
    # message of a pass

    # When the command receives the input for an edit of a template
    code, out, err = _run_hook(
        tmp_path,
        f"{TEMPLATES}/feature.leaf.md",
        check_exit=0,
        output="The templates pass.",
    )

    # Then it ran the check and exits 0 with no output, so the message of a pass
    # is not printed
    assert check_was_called(tmp_path)
    assert (code, out, err) == (0, "", "")


@pytest.mark.slow
def test_the_hook_passes_warnings_as_additional_context(tmp_path: Path) -> None:
    """Exit-0 warnings are returned as non-blocking `additionalContext` JSON."""
    # Given the hook's command and a fake `uv` that exits 0 with a warning
    warning = "warning: .agents/wio/templates/a.md:9: A repeat"

    # When the command receives the input for an edit of a template
    code, out, err = _run_hook(
        tmp_path, f"{TEMPLATES}/feature.leaf.md", check_exit=0, output=warning
    )

    # Then it ran the check, exits 0 without blocking, and emits the warning JSON
    assert check_was_called(tmp_path)
    assert_additional_context(code, out, err, warning)


@pytest.mark.slow
@pytest.mark.parametrize("check_exit", [2, 70], ids=["refused", "crashed"])
def test_the_hook_does_not_block_an_edit_when_the_check_cannot_run(
    tmp_path: Path, check_exit: int
) -> None:
    """AC-3: a check that exits with anything but 1 gives exit 0 and no output."""
    # Given the hook's command and a fake `uv` for a check that exits 2, as a
    # config with an error makes the real one, and one that exits 70

    # When the command receives the input for an edit of a template
    code, out, err = _run_hook(
        tmp_path, f"{TEMPLATES}/feature.leaf.md", check_exit=check_exit
    )

    # Then it ran the check and exits 0 with no output
    assert check_was_called(tmp_path)
    assert (code, out, err) == (0, "", "")


def test_prek_runs_the_check_when_a_template_is_in_the_commit() -> None:
    """AC-4: `wio-check` in `prek.toml` matches templates and passes no file names."""
    # Given `prek.toml`
    prek = tomllib.loads((ROOT / "prek.toml").read_text())

    # When its consolidated `wio-check` hook is read
    hooks = [
        hook
        for repo in prek["repos"]
        for hook in repo["hooks"]
        if hook.get("id") == "wio-check"
    ]

    # Then it runs `uv run wio check`, matches `.agents/wio/templates/` files,
    # excludes unrelated paths, and passes no file names
    assert len(hooks) == 1
    hook = hooks[0]
    assert hook["entry"] == "uv run wio check"
    assert hook["pass_filenames"] is False
    pattern = hook["files"]
    matched = [
        ".agents/wio/templates/feature.leaf.md",
        ".agents/wio/templates/sub/other.md",
    ]
    others = [
        "src/wio/cli/x.py",
        ".agents/wio/other.toml",
        "tests/fixtures/templates/check-pass/.agents/wio/templates/feature.draft.md",
    ]
    assert all(re.search(pattern, path) for path in matched)
    assert not any(re.search(pattern, path) for path in others)


def _section_seven() -> str:
    """Read section 7 of `docs/workflow.md`, on one line.

    Returns:
        The text from its heading to the end of the file, whitespace collapsed.
    """
    text = (ROOT / "docs" / "workflow.md").read_text()
    return " ".join(text[text.index("\n## 7. ") :].split())


def test_the_workflow_describes_both_hooks() -> None:
    """AC-5: section 7 shows the `PostToolUse` entry and `wio-check` `prek` hook."""
    # Given `docs/workflow.md`

    # When its section 7 is read
    text = _section_seven()

    # Then it says that workflow files are checked after every edit and before
    # every commit that changes them, shows the `.claude/settings.json` entry,
    # names the `wio-check` `prek` hook, and says that each project decides how
    assert "after every edit and before every commit" in text
    assert '"PostToolUse"' in text
    assert ".agents/wio/config.toml" in text
    assert ".agents/wio/templates/" in text
    assert "`wio check`" in text
    assert "`wio-check` hook of [`prek.toml`]" in text
    assert "each project decides how its harness runs" in text
