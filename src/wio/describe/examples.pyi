# SPDX-License-Identifier: Apache-2.0
"""Typed boundaries for `wio describe --example` models, lookup, and rendering."""

from collections.abc import Sequence
from dataclasses import dataclass

@dataclass(frozen=True)
class ExampleFile:
    """One deterministic file snippet included in a `DescribeExample`.

    Guarantees:
        - `path` is a non-empty repo-relative POSIX path.
        - `content` is deterministic UTF-8 text with LF line endings and no
          timestamps.
    """

    path: str
    content: str

@dataclass(frozen=True)
class DescribeExample:
    """One self-contained usage example for the engine or a subcommand.

    Guarantees:
        - `title` is a non-empty human-readable heading.
        - `commands` holds deterministic `wio` commands or trailer invocations.
        - `files` holds ordered `ExampleFile` entries whose extracted files pass
          the corresponding `wio ... check` commands (directly for
          `engine_examples`, or overlaid onto that scaffold for
          `command_examples`).
    """

    title: str
    commands: tuple[str, ...]
    files: tuple[ExampleFile, ...] = ()

def engine_examples() -> tuple[DescribeExample, ...]:
    """Return the end-to-end example(s) for `wio describe --example`.

    Guarantees:
        - Returns a non-empty tuple of deterministic, timestamp-free examples.
        - Includes `ExampleFile` entries for config, template, contract,
          ruleset, and rule files plus sample commands and `Wio-*` trailers.
        - Extracting the files into an empty git repository passes
          `wio config check`, `wio templates check`, `wio contracts check`, and
          `wio rules check`; committing with the printed trailers reaches a
          ready stage in `wio next` and passes `wio trailers check`.
    """
    ...

def command_examples(name: str) -> tuple[DescribeExample, ...]:
    """Return semantically relevant example(s) for one registered subcommand.

    Guarantees:
        - Returns a non-empty tuple of deterministic, timestamp-free examples
          for every command in `registered_commands()`.
        - Each example exercises `name`'s live `wio <name>` forms and valid
          config, template, contract, rule, or trailer syntax; commands that
          depend on the shared project scaffold point to
          `wio describe --example` rather than duplicating it.

    Args:
        name: Registered subcommand name.

    Returns:
        Ordered `DescribeExample` entries for `name`.

    Raises:
        WioError: If `name` is not in `registered_commands()`, with a message
            listing all valid command names.
    """
    ...

def render_examples_text(examples: Sequence[DescribeExample]) -> str:
    """Render examples as deterministic text with labeled `File: <path>` blocks.

    Guarantees:
        - Renders each example's title, sample commands, and each `ExampleFile`
          with a `File: <path>` label followed by a fenced code block.
        - Deterministic and timestamp-free, ending in a single newline (or an
          empty string when `examples` is empty).

    Args:
        examples: Ordered examples to render.

    Returns:
        Rendered example text section.
    """
    ...

def examples_payload(examples: Sequence[DescribeExample]) -> list[dict[str, object]]:
    """Convert `DescribeExample` objects into JSON-serializable dictionaries.

    Guarantees:
        - Each item has keys `title: str`, `commands: list[str]`, and
          `files: list[{"path": str, "content": str}]`.
        - Preserves input order without timestamps.

    Args:
        examples: Ordered examples to serialize.

    Returns:
        List of dictionaries suitable for the JSON `"examples"` field.
    """
    ...
