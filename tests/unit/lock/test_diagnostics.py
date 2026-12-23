# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.lock.api.check_lockfile_diagnostics`."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from tests.unit.config.fakes import ROOT, MemoryFileSystem, make_config
from wio.lock.api import (
    LOCKFILE_PATH,
    build_snapshot,
    check_lockfile_diagnostics,
    serialize,
)
from wio.models.diagnostics import Diagnostic

if TYPE_CHECKING:
    from wio.models.skill import FoundSkill


@dataclass(frozen=True)
class _FakeSkills:
    """In-memory `SkillLookup` fake."""

    skills: dict[str, FoundSkill]

    def find_skill(self, name: str) -> FoundSkill | None:
        """Return the configured `FoundSkill`, or `None` when absent."""
        return self.skills.get(name)


def test_check_lockfile_diagnostics_returns_empty_when_absent() -> None:
    """AC-1: absent `.agents/wio/wio.lock` obeys `missing_is_error`."""
    # Given a repository without `.agents/wio/wio.lock`
    files = MemoryFileSystem({ROOT / ".agents/wio/config.toml": "[works]\n"})
    config = make_config()

    # When lockfile diagnostics are checked with default and missing_is_error=True
    found_default = check_lockfile_diagnostics(ROOT, config, files, _FakeSkills({}))
    found_error = check_lockfile_diagnostics(
        ROOT, config, files, _FakeSkills({}), missing_is_error=True
    )

    # Then default is empty and missing_is_error=True emits one error diagnostic
    assert found_default == ()
    assert found_error == (
        Diagnostic(
            "error",
            LOCKFILE_PATH,
            "Missing lockfile. Run `wio lock` to generate it.",
        ),
    )


def test_check_lockfile_diagnostics_reports_malformed_lockfile() -> None:
    """AC-4: unreadable or malformed `.agents/wio/wio.lock` emits one error."""
    # Given a repository with malformed TOML in `.agents/wio/wio.lock`
    files = MemoryFileSystem(
        {
            ROOT / ".agents/wio/config.toml": "[works]\n",
            ROOT / LOCKFILE_PATH: "not valid = [toml\n",
        }
    )
    config = make_config()

    # When lockfile diagnostics are checked
    found = check_lockfile_diagnostics(ROOT, config, files, _FakeSkills({}))

    # Then one error diagnostic at `.agents/wio/wio.lock` is emitted
    assert len(found) == 1
    assert found[0].severity == "error"
    assert found[0].where == LOCKFILE_PATH


def test_check_lockfile_diagnostics_reports_drift_and_passes_when_synced() -> None:
    """AC-4: drifted lockfile emits one error per `DiffEntry`; synced emits none."""
    # Given a repository with a synced lockfile and then a modified template
    files = MemoryFileSystem(
        {
            ROOT / ".agents/wio/config.toml": "[works]\n",
            ROOT / ".agents/wio/templates/a.md": "# A\n",
        }
    )
    config = make_config()
    skills = _FakeSkills({})
    files.write_text(
        ROOT / LOCKFILE_PATH, serialize(build_snapshot(ROOT, config, files, skills))
    )

    # When checked before and after editing a template
    synced = check_lockfile_diagnostics(ROOT, config, files, skills)
    files.write_text(ROOT / ".agents/wio/templates/a.md", "# A v2\n")
    drifted = check_lockfile_diagnostics(ROOT, config, files, skills)

    # Then synced is empty and drifted reports the changed template entry
    assert synced == ()
    assert drifted == (Diagnostic("error", LOCKFILE_PATH, "changed: templates a"),)
