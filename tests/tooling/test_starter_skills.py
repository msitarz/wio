# SPDX-License-Identifier: Apache-2.0
"""Tooling test ensuring bundled starter skills match `.agents/skills/`."""

import pytest


@pytest.mark.skip(reason="stubbed in architecture; implement in implementation stage")
def test_bundled_starter_skills_match_repo_copies_byte_for_byte() -> None:
    """AC-5: `src/wio/init/skills/` stays byte-identical to `.agents/skills/`."""
    # Given `.agents/skills/<name>/SKILL.md` and `src/wio/init/skills/<name>/SKILL.md`
    # for every name in `STARTER_SKILL_NAMES`

    # When each pair of files is read as raw bytes

    # Then every bundled starter skill matches its repository copy byte-for-byte
    pytest.skip("stubbed in architecture")
