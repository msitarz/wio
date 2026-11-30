# SPDX-License-Identifier: Apache-2.0
"""Tests that this repository's templates are named by their files."""

import re
import subprocess
import tomllib

import pytest

from tests.tooling.own import ROOT, SCRIPT, hash_files

pytestmark = pytest.mark.slow

TEMPLATES = ROOT / ".agents" / "wio" / "templates"
NAMES = tuple(sorted(path.stem for path in TEMPLATES.glob("*.md")))
_CONFIG = tomllib.loads((ROOT / ".agents" / "wio" / "config.toml").read_text("utf-8"))
KINDS: dict[str, str] = _CONFIG["templates"]["kinds"]
SAMPLE_KIND, SAMPLE_ENTRY = next(iter(KINDS.items()))
SAMPLE_TEMPLATE = NAMES[-1]


def test_the_repository_lists_its_templates_by_their_files() -> None:
    """AC-7: `wio templates list` names every template file in the repository."""
    # Given the delivered tree

    # When `wio templates list` runs in it
    done = subprocess.run(
        [str(SCRIPT), "templates", "list"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    # Then it lists every template file and marks the configured entry
    lines = done.stdout.splitlines()
    names = [
        line.split()[0] for line in lines if line.startswith("  ") and line[2] != " "
    ]
    assert NAMES
    assert lines[0] == SAMPLE_KIND
    assert lines[1].split()[:2] == [SAMPLE_ENTRY, "[entry]"]
    assert names == list(NAMES)
    assert (done.returncode, done.stderr) == (0, "")


@pytest.mark.parametrize("name", NAMES)
def test_a_template_of_the_repository_has_no_name_key(name: str) -> None:
    """AC-7: the file names the template, so its block has no `name` key."""
    # Given the block of a template of this repository
    text = (TEMPLATES / f"{name}.md").read_text(encoding="utf-8")
    block = text.removeprefix("<!-- wio\n").split("\n-->\n", maxsplit=1)[0]

    # When the block is read as TOML
    data = tomllib.loads(block)

    # Then it has no `name` key
    assert "name" not in data


def _wio(*arguments: str) -> tuple[str, str, int]:
    """Run `wio templates` in this repository.

    Args:
        *arguments: The arguments after `wio templates`.

    Returns:
        Standard output, standard error and the exit code.
    """
    done = subprocess.run(
        [str(SCRIPT), "templates", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout, done.stderr, done.returncode


def test_the_repository_lists_the_configured_kind_with_its_entry() -> None:
    """Parent AC-3: `list --kind <kind>` shows the kind's templates and entry."""
    # Given this repository and a configured template kind

    # When `wio templates list --kind <kind>` runs
    out, err, code = _wio("list", "--kind", SAMPLE_KIND)

    # Then it lists the configured entry marked `[entry]` and all templates of the kind
    lines = out.splitlines()
    names = [line.split()[0] for line in lines if line.startswith("  ")]
    expected = [name for name in NAMES if name.startswith(f"{SAMPLE_KIND}.")]
    assert lines[1].split()[:2] == [SAMPLE_ENTRY, "[entry]"]
    assert [name for name in names if name.startswith(f"{SAMPLE_KIND}.")] == expected
    assert (err, code) == ("", 0)


def test_the_skeleton_of_a_template_has_no_template_only_keys() -> None:
    """Parent AC-3: no `name`, `kind`, `shape`, `description`, `[actions]` or list."""
    # Given this repository and a discovered template

    # When `wio templates show <template>` runs
    out, err, code = _wio("show", SAMPLE_TEMPLATE)

    # Then its block has no `name`, `kind`, `shape`, `description` or `actions`,
    # its body has no directive comment, and nothing else is written
    block = out.removeprefix("<!-- wio\n").split("\n-->\n", maxsplit=1)[0]
    assert out.startswith(f'<!-- wio\ntemplate = "{SAMPLE_TEMPLATE}"\n')
    keys = set(tomllib.loads(block))
    assert keys.isdisjoint({"name", "kind", "shape", "description", "actions"})
    assert "template" in keys
    assert re.search(r"<!--\s*wio:", out) is None
    assert (err, code) == ("", 0)


def test_the_repository_templates_pass_the_check() -> None:
    """Parent AC-3: `wio templates check` passes on this repository."""
    # Given this repository

    # When `wio templates check` runs
    out, err, code = _wio("check")

    # Then it passes
    assert (out, err, code) == ("The templates pass.\n", "", 0)


def test_no_command_changes_a_template() -> None:
    """Parent AC-3: `list`, `show` and `check` leave every template as it was."""
    # Given this repository's templates and a hash of each file
    before = hash_files(TEMPLATES)

    # When `wio templates list`, `show` and `check` run on them
    for arguments in (("list",), ("show", SAMPLE_TEMPLATE), ("check",)):
        _wio(*arguments)

    # Then the hash of every template is unchanged
    assert before
    assert hash_files(TEMPLATES) == before


@pytest.mark.parametrize(
    "arguments",
    [("list",), ("show", SAMPLE_TEMPLATE), ("check",)],
    ids=["list", "show", "check"],
)
def test_a_command_prints_the_same_twice(arguments: tuple[str, ...]) -> None:
    """Parent AC-3: the output of each command is identical on every run."""
    # Given this repository's templates

    # When the command runs twice
    first = _wio(*arguments)
    second = _wio(*arguments)

    # Then the two outputs are identical
    assert first == second
