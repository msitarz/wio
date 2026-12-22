# SPDX-License-Identifier: Apache-2.0
"""Unit tests for bundled starter skills in `wio.init.skills`."""

from wio.init import (
    CLAUDE_SKILLS_DIR,
    STARTER_SKILL_NAMES,
    STARTER_SKILLS_DIR,
    StarterSkill,
    starter_skills,
)


def test_starter_skills_constants_and_sorted_payloads() -> None:
    """AC-1: constants and `starter_skills()` return sorted deterministic payloads."""
    # Given the bundled starter skills under `wio/init/skills/`

    # When `starter_skills()` is called repeatedly
    first = starter_skills()
    second = starter_skills()

    # Then constants match, paths are `.agents/skills/<name>/SKILL.md`, and
    # contents are deterministic UTF-8 LF text ending in a single newline
    assert STARTER_SKILLS_DIR == ".agents/skills"
    assert CLAUDE_SKILLS_DIR == ".claude/skills"
    assert STARTER_SKILL_NAMES == (
        "wio-analyse",
        "wio-define-meta",
        "wio-guide",
        "wio-workflow-tune",
    )
    assert first == second
    assert len(first) == 4
    assert all(isinstance(skill, StarterSkill) for skill in first)
    assert tuple(skill.name for skill in first) == STARTER_SKILL_NAMES
    assert tuple(skill.path for skill in first) == tuple(
        f".agents/skills/{name}/SKILL.md" for name in STARTER_SKILL_NAMES
    )
    for skill in first:
        assert skill.content
        assert skill.content.encode("utf-8").decode("utf-8") == skill.content
        assert "\r" not in skill.content
        assert skill.content.endswith("\n")
        assert not skill.content.endswith("\n\n")
