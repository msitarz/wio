# SPDX-License-Identifier: Apache-2.0
"""Ports consumed by `wio.check`."""

from typing import Literal, Protocol

from wio.models.config import Config
from wio.models.diagnostics import Diagnostic

type CheckTopic = Literal["config", "templates", "contracts", "rules", "lock"]
"""One of the five repository validation subjects checked by `wio check`."""

class ConfigLoader(Protocol):
    """Port that loads and validates `.agents/wio/config.toml` once per run."""

    def load(self) -> tuple[Config | None, tuple[Diagnostic, ...]]:
        """Load and validate `.agents/wio/config.toml` from the repository root.

        Guarantees:
            - Returns `(config, diagnostics)` where `config` is `None` when any
              diagnostic has `severity == "error"`, and `diagnostics` is ordered
              by `sort_diagnostics`.
            - Warnings and notes never prevent returning a `Config`.

        Returns:
            A `(config, diagnostics)` pair.

        Raises:
            ConfigurationError: If outside a git repository, or if
                `.agents/wio/config.toml` is missing or unreadable.
        """
        ...

class TemplatesChecker(Protocol):
    """Port that validates project templates using a pre-loaded `Config`."""

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project templates against `config`.

        Args:
            config: Validated project configuration.

        Returns:
            Diagnostics emitted by template validation.
        """
        ...

class ContractsChecker(Protocol):
    """Port that validates project Work contracts using a pre-loaded `Config`."""

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project Work contracts against `config`.

        Args:
            config: Validated project configuration.

        Returns:
            Diagnostics emitted by contract validation.
        """
        ...

class RulesChecker(Protocol):
    """Port that validates project rules using a pre-loaded `Config`."""

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate all project rules against `config`.

        Args:
            config: Validated project configuration.

        Returns:
            Diagnostics emitted by rule validation.
        """
        ...

class LockChecker(Protocol):
    """Port that validates `.agents/wio/wio.lock` using a pre-loaded `Config`."""

    def check(self, config: Config) -> tuple[Diagnostic, ...]:
        """Validate `.agents/wio/wio.lock` against the working tree when present.

        Guarantees:
            - Returns `()` when `.agents/wio/wio.lock` does not exist.
            - Returns `error` diagnostics at `.agents/wio/wio.lock` on parse
              failure or snapshot drift.

        Args:
            config: Validated project configuration.

        Returns:
            Diagnostics emitted by lockfile validation.
        """
        ...
