# SPDX-License-Identifier: Apache-2.0
"""Models, lookup, and rendering for `wio describe --example`."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from wio.describe.registry import registered_commands
from wio.errors import WioError

if TYPE_CHECKING:
    from collections.abc import Sequence

_SUFFIX_LANGUAGES: dict[str, str] = {
    ".md": "markdown",
    ".toml": "toml",
}


@dataclass(frozen=True)
class ExampleFile:
    """One deterministic file snippet included in a `DescribeExample`.

    Attributes:
        path: Repo-relative POSIX path for the example file.
        content: Deterministic UTF-8 content with LF line endings.
    """

    path: str
    content: str


@dataclass(frozen=True)
class DescribeExample:
    """One self-contained usage example for the engine or a subcommand.

    Attributes:
        title: Human-readable heading describing the example.
        commands: Ordered sample `wio` commands or trailer invocations.
        files: Ordered `ExampleFile` snippets accompanying the example.
    """

    title: str
    commands: tuple[str, ...]
    files: tuple[ExampleFile, ...] = ()


def engine_examples() -> tuple[DescribeExample, ...]:
    """Return the end-to-end example(s) for `wio describe --example`.

    Returns:
        Non-empty tuple of deterministic, timestamp-free examples.
    """
    return (
        DescribeExample(
            title="End-to-end wio workflow (stub)",
            commands=("wio init", "wio next"),
        ),
    )


def command_examples(name: str) -> tuple[DescribeExample, ...]:
    """Return semantically relevant example(s) for one registered subcommand.

    Args:
        name: Registered subcommand name.

    Returns:
        Ordered `DescribeExample` entries for `name`.

    Raises:
        WioError: If `name` is not in `registered_commands()`, with a message
            listing all valid command names.
    """
    valid = registered_commands()
    if name not in valid:
        choices = ", ".join(valid)
        message = f"unknown command {name!r}; valid commands are: {choices}"
        raise WioError(message)
    return (
        DescribeExample(
            title=f"Using wio {name} (stub)",
            commands=(f"wio {name}",),
        ),
    )


def _fence_for(content: str) -> str:
    """Return a backtick fence longer than any backtick run in `content`."""
    longest = max(
        (len(match.group(0)) for match in re.finditer(r"`+", content)),
        default=0,
    )
    return "`" * max(3, longest + 1)


def _render_file(file: ExampleFile) -> list[str]:
    """Render one `ExampleFile` as a labeled `File: <path>` fenced block."""
    fence = _fence_for(file.content)
    language = _SUFFIX_LANGUAGES.get(Path(file.path).suffix, "")
    body = file.content.rstrip("\n")
    return [f"File: {file.path}", f"{fence}{language}", body, fence]


def _render_example(example: DescribeExample) -> str:
    """Render one `DescribeExample` block with its commands and files."""
    lines = [example.title]
    if example.commands:
        lines.append("Commands:")
        lines.extend(f"  {command}" for command in example.commands)
    for file in example.files:
        lines.extend(["", *_render_file(file)])
    return "\n".join(lines)


def render_examples_text(examples: Sequence[DescribeExample]) -> str:
    """Render examples as deterministic text with labeled `File: <path>` blocks.

    Args:
        examples: Ordered examples to render.

    Returns:
        Rendered example text ending in a single newline, or `""` when empty.
    """
    if not examples:
        return ""
    return "\n\n".join(_render_example(example) for example in examples) + "\n"


def examples_payload(examples: Sequence[DescribeExample]) -> list[dict[str, object]]:
    """Convert `DescribeExample` objects into JSON-serializable dictionaries.

    Args:
        examples: Ordered examples to serialize.

    Returns:
        List of dictionaries suitable for the JSON `"examples"` field.
    """
    return [
        {
            "title": example.title,
            "commands": list(example.commands),
            "files": [
                {"path": file.path, "content": file.content} for file in example.files
            ],
        }
        for example in examples
    ]
