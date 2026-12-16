# SPDX-License-Identifier: Apache-2.0
"""Topic selection and command execution for `wio check`."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

from wio.formats import render_check
from wio.models.diagnostics import has_error

if TYPE_CHECKING:
    from argparse import Namespace
    from collections.abc import Callable, Sequence

    from wio.check.ports import (
        CheckTopic,
        ConfigLoader,
        ContractsChecker,
        LockChecker,
        RulesChecker,
        TemplatesChecker,
    )
    from wio.io.ports import Stdio
    from wio.models.config import Config
    from wio.models.diagnostics import Diagnostic

_CANONICAL_TOPICS: Final[tuple[CheckTopic, ...]] = (
    "config",
    "templates",
    "contracts",
    "rules",
    "lock",
)

PASSES: Final = "All checks pass."
"""Banner written to `stdout` in text mode when no diagnostics are emitted."""


class Arguments:
    """Attributes populated by `wio.check.CheckSpec.configure`.

    Attributes:
        topics: Requested positional check topics.
        json: Whether to format diagnostics as a JSON array.
    """

    topics: Sequence[CheckTopic]
    json: bool


def select_topics(topics: Sequence[CheckTopic]) -> tuple[CheckTopic, ...]:
    """Resolve requested check topics into canonical deduplicated order.

    Args:
        topics: Positional check topics parsed from the CLI.

    Returns:
        All five topics when `topics` is empty, otherwise the requested topics
        deduplicated in canonical order.
    """
    if not topics:
        return _CANONICAL_TOPICS
    requested = frozenset(topics)
    return tuple(topic for topic in _CANONICAL_TOPICS if topic in requested)


@dataclass(frozen=True)
class CheckCommand:
    """Run consolidated `wio check [<topic> ...] [--json]` across selected topics.

    Attributes:
        config_loader: Loads and validates `.agents/wio/config.toml` once.
        templates: Validates project templates using the loaded `Config`.
        contracts: Validates project Work contracts using the loaded `Config`.
        rules: Validates project rules using the loaded `Config`.
        lock: Validates `.agents/wio/wio.lock` when present using the loaded
            `Config`.
    """

    config_loader: ConfigLoader
    templates: TemplatesChecker
    contracts: ContractsChecker
    rules: RulesChecker
    lock: LockChecker

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Execute consolidated checks across selected topics and write output.

        Args:
            args: Parsed CLI namespace carrying `topics` and `json`.
            stdio: Standard streams for output.

        Returns:
            `0` when no `error` diagnostic is present, or `1` when any `error`
            diagnostic is present.

        Raises:
            ConfigurationError: Propagated from `config_loader.load()` when the
                repository or `.agents/wio/config.toml` is missing or
                unreadable.
        """
        arguments = cast("Arguments", args)
        config, config_diagnostics = self.config_loader.load()
        if config is None:
            rendered = render_check(
                config_diagnostics, as_json=arguments.json, passes=PASSES
            )
            stdio.stdout.write(rendered)
            return 1
        selected = select_topics(arguments.topics)
        diagnostics = self._collect(config, config_diagnostics, selected)
        rendered = render_check(diagnostics, as_json=arguments.json, passes=PASSES)
        stdio.stdout.write(rendered)
        return 1 if has_error(diagnostics) else 0

    def _collect(
        self,
        config: Config,
        config_diagnostics: tuple[Diagnostic, ...],
        selected: tuple[CheckTopic, ...],
    ) -> list[Diagnostic]:
        """Collect diagnostics across config and selected downstream checkers.

        Args:
            config: Validated project configuration.
            config_diagnostics: Non-error diagnostics emitted during config load.
            selected: Canonical tuple of active check topics.

        Returns:
            Aggregated diagnostics from every selected topic.
        """
        collected: list[Diagnostic] = (
            list(config_diagnostics) if "config" in selected else []
        )
        checkers: tuple[
            tuple[CheckTopic, Callable[[Config], tuple[Diagnostic, ...]]], ...
        ] = (
            ("templates", self.templates.check),
            ("contracts", self.contracts.check),
            ("rules", self.rules.check),
            ("lock", self.lock.check),
        )
        for topic, check_fn in checkers:
            if topic in selected:
                collected.extend(check_fn(config))
        return collected
