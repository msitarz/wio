# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for guiding dependent actions through publication."""

import pytest


@pytest.mark.skip(reason="Publication blockers are wired in the next delivery stage.")
def test_publication_prerequisites_block_dependent_stage_advice() -> None:
    """Configured completion refs block dependent and terminal actions until landed."""
    # Given actions ordered by after with completion_ref configured
    # When wio next runs before and after landing
    # Then dependent advice is blocked until the matching run lands on the ref


@pytest.mark.skip(reason="Publication blockers are wired in the next delivery stage.")
def test_both_cli_forms_expose_actionable_ref_blockers() -> None:
    """Aggregate and targeted wio next expose completion_blockers in text and JSON."""
    # Given one Work awaiting publication and one unrelated ready Work
    # When wio next and wio next <work> run in text and JSON
    # Then both include the waiting Work with completion_blockers and null command


@pytest.mark.skip(reason="Publication blockers are wired in the next delivery stage.")
def test_unconfigured_workflows_keep_existing_behavior() -> None:
    """Workflows without completion_ref keep existing readiness and rendering."""
    # Given a repository with no completion_ref settings
    # When both forms of wio next run in text and JSON
    # Then output matches existing behavior and omits completion_blockers
