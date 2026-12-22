# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for bundled repo-agnostic starter skill payloads."""

from dataclasses import dataclass

STARTER_SKILLS_DIR: str
"""Repo-relative POSIX directory for starter skills (`.agents/skills`)."""

CLAUDE_SKILLS_DIR: str
"""Repo-relative POSIX directory for Claude Code symlinks (`.claude/skills`)."""

STARTER_SKILL_NAMES: tuple[str, ...]
"""Sorted tuple of the four bundled repo-agnostic starter skill names.

Contains `("wio-analyse", "wio-define-meta", "wio-guide", "wio-workflow-tune")`.
"""

@dataclass(frozen=True)
class StarterSkill:
    """One bundled starter skill payload ready to write to a repository.

    Guarantees:
        - `name` is one of `STARTER_SKILL_NAMES`.
        - `path` is the repo-relative POSIX path
          `.agents/skills/<name>/SKILL.md`.
        - `content` is deterministic UTF-8 text with LF line endings and a
          single trailing newline.
    """

    name: str
    path: str
    content: str

def starter_skills() -> tuple[StarterSkill, ...]:
    """Load all bundled starter skills offline in sorted order by `name`.

    Guarantees:
        - Returns one `StarterSkill` for each name in `STARTER_SKILL_NAMES`,
          sorted by `name`.
        - Reads exclusively from bundled package data under
          `wio/init/skills/<name>/SKILL.md` via `importlib.resources.files`.
        - Performs zero network I/O, embeds no timestamps, and returns
          byte-identical UTF-8 LF text with a single trailing newline across
          repeated calls.

    Returns:
        Sorted tuple of all four bundled `StarterSkill` payloads.
    """
    ...
