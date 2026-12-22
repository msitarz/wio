# SPDX-License-Identifier: Apache-2.0
"""Tooling test ensuring bundled starter skills match `.agents/skills/`."""

from pathlib import Path

from wio.init import STARTER_SKILL_NAMES

ROOT = Path(__file__).resolve().parents[2]


def test_bundled_starter_skills_match_repo_copies_byte_for_byte() -> None:
    """AC-5: `src/wio/init/skills/` stays byte-identical to `.agents/skills/`."""
    # Given `.agents/skills/<name>/SKILL.md` and `src/wio/init/skills/<name>/SKILL.md`
    # for every name in `STARTER_SKILL_NAMES`
    pairs = [
        (
            ROOT / ".agents" / "skills" / name / "SKILL.md",
            ROOT / "src" / "wio" / "init" / "skills" / name / "SKILL.md",
        )
        for name in STARTER_SKILL_NAMES
    ]

    # When each pair of files is read as raw bytes
    contents = [(repo.read_bytes(), bundled.read_bytes()) for repo, bundled in pairs]

    # Then every bundled starter skill matches its repository copy byte-for-byte
    assert len(contents) == 4
    for (repo_path, bundled_path), (repo_bytes, bundled_bytes) in zip(
        pairs, contents, strict=True
    ):
        assert repo_bytes == bundled_bytes, f"{bundled_path} differs from {repo_path}"
