# SPDX-License-Identifier: Apache-2.0
"""Bundled repo-agnostic starter skill payloads for `wio init`."""

from dataclasses import dataclass

STARTER_SKILLS_DIR: str = ".agents/skills"
CLAUDE_SKILLS_DIR: str = ".claude/skills"
STARTER_SKILL_NAMES: tuple[str, ...] = (
    "wio-analyse",
    "wio-define-meta",
    "wio-guide",
    "wio-workflow-tune",
)


@dataclass(frozen=True)
class StarterSkill:
    """One bundled starter skill payload ready to write to a repository.

    Attributes:
        name: Starter skill name from `STARTER_SKILL_NAMES`.
        path: Repo-relative POSIX path `.agents/skills/<name>/SKILL.md`.
        content: Deterministic UTF-8 LF text ending with a single newline.
    """

    name: str
    path: str
    content: str


def starter_skills() -> tuple[StarterSkill, ...]:
    """Load all bundled starter skills offline in sorted order by `name`.

    Stubbed leaf for the wiring skeleton; returns an empty tuple until the
    implementation stage bundles `wio/init/skills/<name>/SKILL.md`.

    Returns:
        Sorted tuple of bundled `StarterSkill` payloads.
    """
    return ()
