# SPDX-License-Identifier: Apache-2.0
"""Unit tests for bundled starter skills in `wio.init.skills`."""

import pytest


@pytest.mark.skip(reason="stubbed in architecture; implement in implementation stage")
def test_starter_skills_constants_and_sorted_payloads() -> None:
    """AC-1: constants and `starter_skills()` return sorted deterministic payloads."""
    # Given the bundled starter skills under `wio/init/skills/`

    # When `starter_skills()` is called repeatedly

    # Then constants match, paths are `.agents/skills/<name>/SKILL.md`, and
    # contents are deterministic UTF-8 LF text ending in a single newline
    pytest.skip("stubbed in architecture")
