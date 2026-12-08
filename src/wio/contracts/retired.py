# SPDX-License-Identifier: Apache-2.0
"""Pure helpers for validating absent `depends_on` ids against retired history."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from wio.contracts.actions import Pipeline, ResolvedAction
    from wio.models.config import Config
    from wio.models.diagnostics import Diagnostic
    from wio.models.retired import RetiredOutcome


def required_dependency_actions(
    resolved: Sequence[ResolvedAction], config: Config
) -> tuple[str, ...]:
    """Derive required dependency actions from a Work's resolved actions.

    Args:
        resolved: The dependent Work's resolved actions.
        config: Loaded project configuration.

    Returns:
        Distinct required dependency action names in first-seen order.
    """
    raise NotImplementedError


def candidate_pipelines(
    action: str,
    config: Config,
    templates: Sequence[Mapping[str, Pipeline] | None],
) -> tuple[tuple[str, ...], ...]:
    """Collect distinct resolved stage tuples for `action` across current sources.

    Args:
        action: The required dependency action name.
        config: Loaded project configuration.
        templates: `[actions]` mappings from the project's current valid
            templates (`None` entries are skipped).

    Returns:
        Distinct non-empty candidate stage tuples for `action`.
    """
    raise NotImplementedError


def retired_dependency_diagnostic(
    work_path: Path,
    dependency_id: str,
    action: str,
    outcome: RetiredOutcome,
) -> Diagnostic | None:
    """Format the diagnostic for one retired-dependency verification outcome.

    Args:
        work_path: Repository-relative path of the dependent Work.
        dependency_id: The absent `depends_on` Work id.
        action: The required dependency action name.
        outcome: Verification result returned by `RetiredDeliveryChecker`.

    Returns:
        An error `Diagnostic`, or `None` when satisfied.
    """
    raise NotImplementedError
