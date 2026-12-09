# SPDX-License-Identifier: Apache-2.0
"""Pure helpers for validating absent `depends_on` ids against retired history."""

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

    Guarantees:
        - Inspects only non-removed entries in `resolved` whose names exist in
          `config.actions`.
        - Parses every entry of `config.actions[name].after` via
          `wio.formats.after_ref.parse_after_ref` and collects the `<action>`
          of every `ScopedRef(scope="dependencies", ...)` entry.
        - Returns distinct action names in first-seen order without hardcoding
          any action name.
        - Pure, deterministic, and never raises.

    Args:
        resolved: The dependent Work's resolved actions.
        config: Loaded project configuration.

    Returns:
        Distinct required dependency action names in first-seen order.
    """
    ...

def candidate_pipelines(
    action: str,
    config: Config,
    templates: Sequence[Mapping[str, Pipeline] | None],
) -> tuple[tuple[str, ...], ...]:
    """Collect distinct resolved stage tuples for `action` across current sources.

    Guarantees:
        - Gathers pipelines declared for `action` in each non-`None` template
          mapping in `templates` and in `config.works.defaults.actions`.
        - Expands stage preset names through `config.stage_presets`, skipping
          unknown presets and empty stage tuples.
        - Returns distinct non-empty stage tuples in first-seen order.
        - Pure, deterministic, and never raises.

    Args:
        action: The required dependency action name.
        config: Loaded project configuration.
        templates: `[actions]` mappings from the project's current valid
            templates (`None` entries are skipped).

    Returns:
        Distinct non-empty candidate stage tuples for `action`.
    """
    ...

def retired_dependency_diagnostic(
    work_path: Path,
    dependency_id: str,
    action: str,
    outcome: RetiredOutcome,
) -> Diagnostic | None:
    """Format the diagnostic for one retired-dependency verification outcome.

    Guarantees:
        - Returns `None` for `Satisfied()`.
        - Returns `Diagnostic("error", work_path.as_posix(), ...)` for every
          other `RetiredOutcome` variant:
          - `NoRecords()`: preserves ``The dependency `<id>` is not a Work``.
          - `Unsatisfied()`: states that `<id>`'s history records do not
            satisfy `<action>` under current pipelines and suggests removing
            `<id>` from `depends_on` if it was delivered under an older
            workflow.
          - `AwaitingRef(ref)`: names `<id>`, `<action>`, and `<ref>`.
          - `RefUnavailable(ref)`: identifies `<id>`, `<action>`, and the
            unavailable `<ref>`.
        - Pure, deterministic, and never raises.

    Args:
        work_path: Repository-relative path of the dependent Work.
        dependency_id: The absent `depends_on` Work id.
        action: The required dependency action name.
        outcome: Verification result returned by `RetiredDeliveryChecker`.

    Returns:
        An error `Diagnostic`, or `None` when satisfied.
    """
    ...
