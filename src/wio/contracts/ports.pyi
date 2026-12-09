# SPDX-License-Identifier: Apache-2.0
"""The ports that `wio.contracts` consumes besides the shared ones.

The component that satisfies each is wired in by `wio.cli`; `wio.contracts`
never imports it. Provisional: `find`, `is_rejected`, `valid_templates`, and
`RetiredDeliveryChecker.check_action` are required as written.
"""

from collections.abc import Sequence
from typing import Protocol

from wio.models.config import Config
from wio.models.retired import RetiredOutcome
from wio.models.template import Template

class TemplateCatalog(Protocol):
    """The templates of a project, as `wio.contracts` asks for them."""

    def find(self, name: str) -> Template | None:
        """Find a template by name.

        Args:
            name: The template's name, which is its file's name without `.md`.

        Returns:
            The template, whose `path` is relative to the repository root, or
            `None` when no template that could be built has that name, so also
            for one whose file has an error that stops it being built.

        Raises:
            ConfigurationError: The config cannot be loaded.
        """
        ...

    def is_rejected(self, name: str) -> bool:
        """Tell whether `wio templates check` reports an error for a template.

        Args:
            name: The template's name, which is its file's name without `.md`.

        Returns:
            True when an error is reported for a file with that name, including
            a template that `find` does not give and the two files of a repeated
            name, and false for a warning alone, for a name that no file has,
            and for every name when the templates directory itself is refused.

        Raises:
            ConfigurationError: The config cannot be loaded.
        """
        ...

    def valid_templates(self) -> tuple[Template, ...]:
        """List every valid template of the project.

        Returns:
            Every template that discovery built and `wio templates check` does
            not reject with an error, in discovery order. Empty when the
            templates directory has no valid templates or is refused.

        Raises:
            ConfigurationError: The config cannot be loaded.
        """
        ...

class RetiredDeliveryChecker(Protocol):
    """Verify whether a retired Work completed a required action in git history.

    Implementations are read-only and resolve `HEAD` and each distinct
    `completion_ref` at most once per checker instance.
    """

    def check_action(
        self,
        work_id: str,
        action: str,
        pipelines: Sequence[tuple[str, ...]],
        config: Config,
    ) -> RetiredOutcome:
        """Evaluate whether `work_id` completed `action` under any candidate pipeline.

        Guarantees:
            - Read-only: never writes to the working tree, git repository, or
              event log.
            - Resolves `HEAD` and each distinct `completion_ref` at most once
              per checker instance (single-snapshot per invocation).
            - Returns `NoRecords()` when `HEAD` has no non-reverted `Wio-*`
              records for `work_id` (including an unborn `HEAD`).
            - Evaluates each candidate pipeline with human-gate bypass enabled
              regardless of `WIO_AUTO`, while enforcing agent-judged gates,
              explicit non-`pass` gate records, standard git revert dropping,
              and `invalidated_by` cutoffs.
            - Requires non-empty consumed stage record evidence (zero-record
              completion of a human-gate-only pipeline never satisfies).
            - When `config.actions[action].completion_ref` is configured,
              returns `Satisfied()` if at least one candidate pipeline produces
              `landed` under `evaluate_action_completion` semantics; otherwise
              returns `AwaitingRef(ref)` if any candidate completed at `HEAD`
              against a readable ref without matching landed evidence,
              `RefUnavailable(ref)` if any candidate completed at `HEAD` and
              `ref` is absent or unreadable, or `Unsatisfied()` if no candidate
              completed at `HEAD`.
            - When `completion_ref` is omitted, evaluates `HEAD` only without
              resolving any other ref.

        Args:
            work_id: The absent `depends_on` Work id to verify.
            action: The required dependency action name.
            pipelines: Candidate resolved stage tuples from current valid
                templates and `[works.defaults.actions]`.
            config: Loaded project configuration.

        Returns:
            The `RetiredOutcome` variant for `(work_id, action)`.
        """
        ...
