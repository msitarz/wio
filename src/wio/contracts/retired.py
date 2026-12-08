# SPDX-License-Identifier: Apache-2.0
"""Pure helpers for validating absent `depends_on` ids against retired history."""

from typing import TYPE_CHECKING

from wio.formats.after_ref import ScopedRef, parse_after_ref
from wio.models.diagnostics import Diagnostic
from wio.models.retired import (
    AwaitingRef,
    NoRecords,
    RefUnavailable,
    RetiredOutcome,
    Satisfied,
    Unsatisfied,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

    from wio.contracts.actions import Pipeline, ResolvedAction
    from wio.models.config import Action, Config


def _dependency_targets(action: Action) -> Iterator[str]:
    """Yield `<action>` names referenced by `@dependencies:<action>` entries."""
    for entry in action.after:
        match parse_after_ref(entry):
            case ScopedRef(scope="dependencies", action=target):
                yield target
            case _:
                pass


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
    actions = (
        target
        for entry in resolved
        if not entry.removed and (action := config.actions.get(entry.name)) is not None
        for target in _dependency_targets(action)
    )
    return tuple(dict.fromkeys(actions))


def _expand_pipeline(pipeline: Pipeline, config: Config) -> tuple[str, ...] | None:
    """Expand a preset name or stage tuple into a non-empty stage tuple."""
    stages = (
        config.stage_presets.get(pipeline) if isinstance(pipeline, str) else pipeline
    )
    return stages or None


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
    sources = [*(t for t in templates if t is not None), config.works.defaults.actions]
    found = (
        _expand_pipeline(mapping[action], config)
        for mapping in sources
        if action in mapping
    )
    return tuple(dict.fromkeys(stages for stages in found if stages is not None))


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
    place = work_path.as_posix()
    match outcome:
        case Satisfied():
            return None
        case NoRecords():
            message = f"The dependency `{dependency_id}` is not a Work"
        case Unsatisfied():
            message = (
                f"The dependency `{dependency_id}` is not an active Work, and its "
                f"history records do not satisfy action `{action}` under the current "
                f"pipelines; remove `{dependency_id}` from `depends_on` if it was "
                "already delivered under an older workflow"
            )
        case AwaitingRef(ref=ref):
            message = (
                f"The dependency `{dependency_id}` completed action `{action}` "
                f"locally, but it has not landed on `{ref}`"
            )
        case RefUnavailable(ref=ref):
            message = (
                f"The dependency `{dependency_id}` cannot be verified for action "
                f"`{action}` because completion ref `{ref}` is unavailable"
            )
    return Diagnostic("error", place, message)
