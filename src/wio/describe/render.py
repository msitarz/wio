# SPDX-License-Identifier: Apache-2.0
"""Deterministic text and JSON renderers for `wio describe`."""

from dataclasses import asdict
from typing import TYPE_CHECKING

from wio.describe.examples import examples_payload, render_examples_text
from wio.formats import encode_json

if TYPE_CHECKING:
    from collections.abc import Sequence

    from wio.describe.examples import DescribeExample
    from wio.describe.models import (
        CommandDescription,
        EngineDescription,
        ReferenceTable,
    )

type Examples = Sequence[DescribeExample]
"""Ordered examples passed to `wio describe` renderers."""


def render_engine_text(
    engine: EngineDescription,
    examples: Examples = (),
) -> str:
    """Render an `EngineDescription` as concise, deterministic text.

    Args:
        engine: The top-level engine description.
        examples: Optional examples appended when `--example` is requested.

    Returns:
        Multi-line text ending in a single newline.
    """
    lines = [
        f"wio {engine.version}",
        engine.summary,
        "",
        "Exit codes:",
        *(f"  {item.code:<2}  {item.meaning}" for item in engine.exit_codes),
        "",
        "Concepts:",
        *(f"  {item.name:<10}  {item.summary}" for item in engine.concepts),
        "",
        "Commands:",
        *(f"  {item.name:<10}  {item.summary}" for item in engine.commands),
        "",
        "Workflow:",
        *(f"  {item.name}: {item.summary}" for item in engine.workflow),
    ]
    return _finalize_text(lines, examples)


def render_engine_json(engine: EngineDescription, examples: Examples = ()) -> str:
    """Render an `EngineDescription` as single-line JSON ending in a newline."""
    return _render_json(engine, examples)


def render_command_text(
    command: CommandDescription,
    examples: Examples = (),
) -> str:
    """Render a `CommandDescription` as concise, deterministic text.

    Args:
        command: The subcommand description.
        examples: Optional examples appended when `--example` is requested.

    Returns:
        Multi-line text ending in a single newline.
    """
    lines = [
        f"wio {command.name} - {command.summary}",
        "",
        "Forms:",
        *(f"  {form.usage}\n    {form.summary}" for form in command.forms),
        "",
        "Invariants:",
        *(f"  - {item}" for item in command.invariants),
    ]
    for table in command.references:
        lines.extend(_render_reference_table(table))
    return _finalize_text(lines, examples)


def render_command_json(command: CommandDescription, examples: Examples = ()) -> str:
    """Render a `CommandDescription` as single-line JSON ending in a newline."""
    return _render_json(command, examples)


def _finalize_text(lines: list[str], examples: Examples) -> str:
    """Append rendered examples if present and terminate with a single newline."""
    if examples:
        lines.extend(["", "Examples:", render_examples_text(examples).rstrip("\n")])
    return "\n".join(lines) + "\n"


def _render_json(
    description: EngineDescription | CommandDescription,
    examples: Examples = (),
) -> str:
    """Encode a description dataclass as a single-line JSON object."""
    payload = asdict(description)
    if examples:
        payload["examples"] = examples_payload(examples)
    return encode_json(payload) + "\n"


def _render_reference_table(table: ReferenceTable) -> list[str]:
    """Render one code-derived reference table as indented lines."""
    return [
        "",
        f"{table.title}:",
        *(f"  {e.key} ({e.value}): {e.description}" for e in table.entries),
    ]
