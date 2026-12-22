# SPDX-License-Identifier: Apache-2.0
"""Deterministic diffing between two `LockSnapshot` instances."""

from typing import TYPE_CHECKING

from wio.lock.models import DiffEntry, LockSnapshot

if TYPE_CHECKING:
    from collections.abc import Mapping

    from wio.lock.models import LockSection


def diff_snapshots(
    expected: LockSnapshot,
    actual: LockSnapshot,
) -> tuple[DiffEntry, ...]:
    """Compare committed `expected` snapshot against current `actual` snapshot.

    Args:
        expected: Snapshot parsed from `.agents/wio/wio.lock`.
        actual: Snapshot built from the current working tree.

    Returns:
        Deterministic tuple of `DiffEntry` items; empty when identical.
    """
    diffs: list[DiffEntry] = []
    if expected.config != actual.config:
        diffs.append(DiffEntry("config", actual.config.path, "changed"))
    diffs.extend(
        _diff_section(
            "templates",
            {t.name: t for t in expected.templates},
            {t.name: t for t in actual.templates},
        )
    )
    diffs.extend(
        _diff_section(
            "rules",
            {f"{r.ruleset}.{r.code}": r for r in expected.rules},
            {f"{r.ruleset}.{r.code}": r for r in actual.rules},
        )
    )
    diffs.extend(
        _diff_section(
            "skills",
            {s.name: s for s in expected.skills},
            {s.name: s for s in actual.skills},
        )
    )
    return tuple(diffs)


def _diff_section[T](
    section: LockSection,
    expected: Mapping[str, T],
    actual: Mapping[str, T],
) -> list[DiffEntry]:
    """Diff one keyed section in sorted key order."""
    diffs: list[DiffEntry] = []
    for key in sorted(expected.keys() | actual.keys()):
        if key not in expected:
            diffs.append(DiffEntry(section, key, "added"))
        elif key not in actual:
            diffs.append(DiffEntry(section, key, "removed"))
        elif expected[key] != actual[key]:
            diffs.append(DiffEntry(section, key, "changed"))
    return diffs
