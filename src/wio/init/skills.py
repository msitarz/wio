# SPDX-License-Identifier: Apache-2.0
"""Bundled repo-agnostic starter skill payloads for `wio init`."""

from dataclasses import dataclass
from importlib.resources import files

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

    Reads exclusively from bundled package data under
    `wio/init/skills/<name>/SKILL.md` via `importlib.resources.files`.

    Returns:
        Sorted tuple of all four bundled `StarterSkill` payloads.
    """
    skills_root = files("wio.init") / "skills"
    return tuple(
        StarterSkill(
            name=name,
            path=f"{STARTER_SKILLS_DIR}/{name}/SKILL.md",
            content=(skills_root / name / "SKILL.md").read_bytes().decode("utf-8"),
        )
        for name in sorted(STARTER_SKILL_NAMES)
    )
