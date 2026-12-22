# SPDX-License-Identifier: Apache-2.0
"""Typed boundary for validating `Wio-*` record fields against config and Works."""

from collections.abc import Sequence
from dataclasses import dataclass

from wio.models.config import Config
from wio.models.diagnostics import Diagnostic
from wio.trailers.ports import Contracts

@dataclass(frozen=True)
class Field:
    """One field of a parsed or constructed `Wio-*` record.

    Attributes:
        key: The trailer key name, such as `Wio-Pipeline`.
        value: The trailer value text.
        line: 1-based line number in a message, or `None` when constructed
            directly from CLI arguments.
    """

    key: str
    value: str
    line: int | None

def validate_record(
    fields: Sequence[Field], contracts: Contracts, config: Config
) -> list[Diagnostic]:
    """Validate one shape-checked record against `config` and `contracts`.

    Guarantees:
        - Orders diagnostics by record key order with `Wio-Pipeline` placed
          immediately after `Wio-Action` (`Wio-Work`, `Wio-Action`,
          `Wio-Pipeline`, `Wio-Stage`, `Wio-Items`, `Wio-Result`).
        - Ignores `Wio-Work: none` records.
        - Reports an `error` for every stage name in `Wio-Pipeline` absent
          from `config.stages`.
        - For every Work in `Wio-Work` that declares `action` in `contracts`
          (including `HEAD` fallback on retirement commits), requires
          `Wio-Pipeline` to be present and match `contracts.pipeline(work,
          action)` in exact stage set and order; emits an `error` at the
          `Wio-Pipeline` line (or the record's first line when absent).
        - Pure with respect to filesystem and git; reads only through
          `contracts`.

    Args:
        fields: Shape-checked fields of a single record.
        contracts: Port providing Work items and resolved action pipelines.
        config: Loaded project configuration.

    Returns:
        Ordered diagnostics; empty when the record is valid.
    """
    ...

def validate_names(fields: Sequence[Field], config: Config) -> list[Diagnostic]:
    """Validate only declared config names in a record for post-hoc checks.

    Guarantees:
        - Reads no Work contracts.
        - Tolerates an omitted `Wio-Pipeline` with no diagnostic.
        - When `Wio-Pipeline` is present, reports a diagnostic for each stage
          name absent from `config.stages` (turned into warnings by post-hoc
          check callers) alongside unknown action, stage, and gate result
          names.

    Args:
        fields: Fields of a single record.
        config: Loaded project configuration.

    Returns:
        Diagnostics in canonical field order; empty when all named config
        entries exist.
    """
    ...
