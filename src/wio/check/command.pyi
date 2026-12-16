# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for `wio.check.command`: topic selection and `CheckCommand`."""

from argparse import Namespace
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from wio.check.ports import (
    CheckTopic,
    ConfigLoader,
    ContractsChecker,
    LockChecker,
    RulesChecker,
    TemplatesChecker,
)
from wio.io.ports import Stdio

PASSES: Final[str]
"""Banner written to `stdout` in text mode when no diagnostics are emitted."""

def select_topics(topics: Sequence[CheckTopic]) -> tuple[CheckTopic, ...]:
    """Resolve requested check topics into canonical deduplicated order.

    Guarantees:
        - Returns `("config", "templates", "contracts", "rules", "lock")` when
          `topics` is empty.
        - Otherwise returns the requested topics deduplicated in canonical
          order `("config", "templates", "contracts", "rules", "lock")`.
        - Pure, deterministic, and never raises for valid `CheckTopic` values.

    Args:
        topics: Positional check topics parsed from the CLI.

    Returns:
        Canonical tuple of distinct `CheckTopic` values to validate.
    """
    ...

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

        Guarantees:
            - Invokes `config_loader.load()` at most once per call.
            - Lets `ConfigurationError` propagate when the repository or
              `.agents/wio/config.toml` is missing or unreadable (nothing written
              to `stdout`; CLI dispatch exits `2`).
            - When `config` is `None` (invalid config content), writes the
              config diagnostics via `render_check(..., as_json=args.json,
              passes=PASSES)` to `stdio.stdout`, skips `templates`, `contracts`,
              `rules`, and `lock`, writes nothing to `stdio.stderr`, and returns
              `1`.
            - When `config` is valid, invokes each selected downstream checker
              with `config` without short-circuiting on errors, includes
              non-error config diagnostics iff `"config"` is selected, writes
              all collected diagnostics via `render_check(..., as_json=args.json,
              passes=PASSES)` to `stdio.stdout`, and returns `1` when any
              collected diagnostic has `severity == "error"` or `0` otherwise.

        Args:
            args: Parsed CLI namespace carrying `topics` (`Sequence[CheckTopic]`)
                and `json` (`bool`).
            stdio: Standard streams for output.

        Returns:
            `0` when no `error` diagnostic is present (including warnings or
            notes alone), or `1` when any `error` diagnostic is present.
        """
        ...
