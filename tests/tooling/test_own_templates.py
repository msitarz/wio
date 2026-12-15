# SPDX-License-Identifier: Apache-2.0
"""Tests that this repository's templates are named by their files."""

import re
import subprocess
import tomllib
from collections import defaultdict
from typing import TYPE_CHECKING

import pytest

from tests.tooling.own import ROOT, SCRIPT, hash_files

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.slow

TEMPLATES = ROOT / ".agents" / "wio" / "templates"
_CONFIG = tomllib.loads((ROOT / ".agents" / "wio" / "config.toml").read_text("utf-8"))
KINDS: dict[str, str] = _CONFIG["templates"]["kinds"]


def _template_block(path: Path) -> dict[str, object]:
    """Read and decode one template file's leading metadata TOML block.

    Args:
        path: Path to the template Markdown file.

    Returns:
        Decoded metadata mapping from either a comment or TOML frontmatter block.
    """
    text = path.read_text(encoding="utf-8")
    if text.startswith("<!-- wio\n"):
        raw = text.removeprefix("<!-- wio\n").split("\n-->\n", maxsplit=1)[0]
    else:
        raw = text.removeprefix("+++\n").split("\n+++\n", maxsplit=1)[0]
    return tomllib.loads(raw)


def _templates_by_kind() -> dict[str, list[str]]:
    """Group repository template stems by declared metadata `kind`, sorted by both."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for path in sorted(TEMPLATES.rglob("*.md"), key=lambda item: item.stem):
        kind = str(_template_block(path)["kind"])
        grouped[kind].append(path.stem)
    return {kind: grouped[kind] for kind in sorted(grouped)}


def _parse_listing(stdout: str) -> dict[str, list[tuple[str, str]]]:
    """Parse `wio templates list` text output into `{kind: [(name, line)]}`.

    Args:
        stdout: Standard output emitted by `wio templates list`.

    Returns:
        Ordered mapping from each kind header to `(template_name, raw_line)`
        pairs, ignoring description lines indented by four spaces.
    """
    grouped: dict[str, list[tuple[str, str]]] = {}
    current: str | None = None
    for line in stdout.splitlines():
        if line and not line.startswith(" "):
            current = line.strip()
            grouped[current] = []
        elif (
            current is not None and line.startswith("  ") and not line.startswith("   ")
        ):
            name = line.split(maxsplit=1)[0]
            grouped[current].append((name, line))
    return grouped


def _assert_kind_group(
    rows: list[tuple[str, str]], expected_names: list[str], entry: str | None
) -> None:
    """Assert one listed kind group matches its expected template order and entry."""
    assert [name for name, _ in rows] == expected_names
    marked = [name for name, row in rows if "[entry]" in row]
    assert marked == ([entry] if entry is not None else [])


TEMPLATES_BY_KIND = _templates_by_kind()
NAMES = tuple(sorted(name for names in TEMPLATES_BY_KIND.values() for name in names))
SAMPLE_TEMPLATE = NAMES[0]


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

    # Then it groups every template file by kind and marks each configured entry
    listed = _parse_listing(done.stdout)
    assert NAMES
    assert list(listed) == list(TEMPLATES_BY_KIND)
    for kind, expected_names in TEMPLATES_BY_KIND.items():
        _assert_kind_group(listed[kind], expected_names, KINDS.get(kind))
    assert (done.returncode, done.stderr) == (0, "")


@pytest.mark.parametrize("name", NAMES)
def test_a_template_of_the_repository_has_no_name_key(name: str) -> None:
    """AC-7: the file names the template, so its block has no `name` key."""
    # Given the block of a template of this repository
    (path,) = TEMPLATES.rglob(f"{name}.md")

    # When the block is read as TOML
    data = _template_block(path)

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


@pytest.mark.parametrize(("kind", "entry"), sorted(KINDS.items()))
def test_the_repository_lists_the_configured_kind_with_its_entry(
    kind: str, entry: str
) -> None:
    """Parent AC-3: `list --kind <kind>` shows the kind's templates and entry."""
    # Given this repository and a configured template kind

    # When `wio templates list --kind <kind>` runs
    out, err, code = _wio("list", "--kind", kind)

    # Then it lists all templates of the kind and marks the configured entry
    listed = _parse_listing(out)
    assert list(listed) == [kind]
    _assert_kind_group(listed[kind], TEMPLATES_BY_KIND[kind], entry)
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
