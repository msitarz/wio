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

_SAMPLE_CONFIG = """\
# Minimal project configuration with a template, root, preset, and deliver action.

[roots.docs]
paths = ["."]
# <ruleset>.all is built in and selects every rule in the ruleset.
rule_presets = ["demo.all"]

[works]
dir = ".agents/wio/works"
hierarchy = "nesting"

[templates]
dir = ".agents/wio/templates"

[templates.kinds]
feature = "feature.leaf"

[stage_presets]
deliver-feature = ["implement", "review"]

[works.defaults.actions]
deliver = "deliver-feature"

[actions.deliver]
description = "Implement the Work and review the result."

[stages.implement]
goal = "Implement what the Work contract specifies and verify all checks."
roots = ["@work"]

[stages.review]
gate = true
session = "fresh"
goal = "Review the implementation against the Work contract."
roots = ["@work"]
"""

_SAMPLE_TEMPLATE = """\
<!-- wio
kind = "feature"
shape = "leaf"
description = "A leaf feature Work."

[actions]
deliver = "deliver-feature"

[contract]
roots = []
depends_on = []
-->

# <Work title>

## Purpose <!-- wio: required -->

<!-- Why this change is needed. -->

## Goals <!-- wio: required, items>=1 -->

<!-- Outcomes this Work delivers. -->

## Acceptance criteria <!-- wio: required, items>=1, pattern=AC-\\d+ -->

<!-- Verifiable acceptance criteria. -->
"""

_SAMPLE_CONTRACT = """\
<!-- wio
id = "aaa111"
template = "feature.leaf"
roots = ["docs"]
depends_on = []
-->

# Sample feature

## Purpose

Demonstrate a complete, validated Work contract.

## Goals

- Deliver the documented sample capability.

## Acceptance criteria

### **AC-1** First verifiable outcome

- **Given** an initialized sample repository.
- **When** `wio next` evaluates the Work.
- **Then** the `deliver` action proposes `implement`.
"""

_SAMPLE_RULESET = """\
# Demo ruleset manifest.
description = "Documentation rules for the sample root."

[families]
DOC = "Documentation"
"""

_SAMPLE_RULE = """\
<!-- wio
code = "DOC001"
name = "describe-the-work"
description = "Keep Work descriptions concise and verifiable."
-->

State the verifiable outcome for every Work before committing.
"""

_SAMPLE_COMMIT_MSG = """\
feat: implement sample Work

Wio-Work: aaa111
Wio-Action: deliver
Wio-Pipeline: implement, review
Wio-Stage: implement
Wio-Items: AC-1
"""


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


_SCAFFOLD_POINTER = "uses the project scaffold from `wio describe --example`"

_SAMPLE_STAGE_OVERRIDES = """\
# Optional human-gate and per-harness stage overrides (merge into config.toml).

[stages.confirm]
gate = true
judge = "human"
# Empty list selects no roots (omitting roots inherits the Work's roots).
roots = []

[stages.review.harnesses.antigravity]
session = "fresh"
next_metadata = "Spawn a fresh subagent for this gate."
"""

_CONFIG_FILE = ExampleFile(".agents/wio/config.toml", _SAMPLE_CONFIG)
_STAGE_OVERRIDES_FILE = ExampleFile("stage-overrides.toml", _SAMPLE_STAGE_OVERRIDES)
_TEMPLATE_FILE = ExampleFile(".agents/wio/templates/feature.leaf.md", _SAMPLE_TEMPLATE)
_CONTRACT_FILE = ExampleFile(".agents/wio/works/sample/README.md", _SAMPLE_CONTRACT)
_RULESET_FILE = ExampleFile(".agents/wio/rules/demo/ruleset.toml", _SAMPLE_RULESET)
_RULE_FILE = ExampleFile(
    ".agents/wio/rules/demo/DOC001-describe-the-work.md", _SAMPLE_RULE
)
_COMMIT_MSG_FILE = ExampleFile("commit-msg.txt", _SAMPLE_COMMIT_MSG)

_PROJECT_FILES: tuple[ExampleFile, ...] = (
    _CONFIG_FILE,
    _TEMPLATE_FILE,
    _CONTRACT_FILE,
    _RULESET_FILE,
    _RULE_FILE,
)

_COMMAND_EXAMPLES: dict[str, tuple[DescribeExample, ...]] = {
    "check": (
        DescribeExample(
            title=(
                "Validate all workflow artifacts or a topic subset "
                f"({_SCAFFOLD_POINTER})"
            ),
            commands=(
                "wio check",
                "wio check rules lock --json",
            ),
        ),
    ),
    "config": (
        DescribeExample(
            title=f"Inspect and validate project configuration ({_SCAFFOLD_POINTER})",
            commands=(
                "wio config check",
                "wio config list --json",
                "wio config show works.dir --json",
            ),
            files=(_STAGE_OVERRIDES_FILE,),
        ),
    ),
    "context": (
        DescribeExample(
            title=(
                "Compile a stage context bundle inline or to a temporary file "
                f"({_SCAFFOLD_POINTER})"
            ),
            commands=(
                "wio context aaa111 deliver implement",
                "wio context aaa111 deliver implement --output",
                "wio context aaa111 deliver implement --inline",
            ),
        ),
    ),
    "contracts": (
        DescribeExample(
            title=(
                f"Create, inspect, and validate Work contracts ({_SCAFFOLD_POINTER})"
            ),
            commands=(
                (
                    'wio contracts new feature --title "Sample feature" --root docs'
                    " && git commit -m 'docs: add sample contract'"
                    ' -m "$(wio trailers none)"'
                ),
                "wio contracts list --json",
                "wio contracts show aaa111 --json",
                "wio contracts skeleton feature.leaf --work aaa111",
                "wio contracts check",
            ),
        ),
    ),
    "describe": (
        DescribeExample(
            title="Inspect offline engine and command documentation",
            commands=(
                "wio describe --example",
                "wio describe config --json --inline",
                "wio describe next --example --output",
            ),
        ),
    ),
    "init": (
        DescribeExample(
            title="Initialize wio config and starter skills in a repository",
            commands=(
                "wio init",
                "wio init --no-skills",
                "wio init --skills-symlink-claude",
            ),
        ),
    ),
    "lock": (
        DescribeExample(
            title=f"Write and verify the workflow lockfile ({_SCAFFOLD_POINTER})",
            commands=(
                "wio lock",
                "wio lock check",
                "wio lock check --json",
            ),
        ),
    ),
    "log": (
        DescribeExample(
            title=(
                "Record a gate review and inspect clone log events "
                f"({_SCAFFOLD_POINTER})"
            ),
            commands=(
                (
                    "wio log review aaa111 deliver review --result pass "
                    "--judge agent --cite AC-1=pass --json"
                ),
                "wio log show aaa111 --json",
            ),
        ),
    ),
    "next": (
        DescribeExample(
            title=(
                "Evaluate ready stages across Works or for one Work "
                f"({_SCAFFOLD_POINTER})"
            ),
            commands=(
                "wio next",
                "wio next aaa111 --json",
            ),
        ),
    ),
    "rules": (
        DescribeExample(
            title=(f"Author, select, and validate project rules ({_SCAFFOLD_POINTER})"),
            commands=(
                "wio rules check",
                "wio rules list --root docs --stage implement --explain",
                "wio rules show demo.DOC001 --json",
                (
                    "wio rules new demo DOC --name cite-sources "
                    '--description "Cite sources."'
                ),
            ),
            files=(_RULESET_FILE, _RULE_FILE),
        ),
    ),
    "templates": (
        DescribeExample(
            title=(
                "Inspect template directives, skeletons, and validation "
                f"({_SCAFFOLD_POINTER})"
            ),
            commands=(
                "wio templates check",
                "wio templates list --kind feature --json",
                "wio templates show feature.leaf",
                "wio templates directives --json",
            ),
            files=(_TEMPLATE_FILE,),
        ),
    ),
    "trailers": (
        DescribeExample(
            title=(
                f"Emit, validate, and fold Wio-* commit trailers ({_SCAFFOLD_POINTER})"
            ),
            commands=(
                "wio trailers none",
                (
                    "git commit -m 'feat: implement sample Work' "
                    '-m "$(wio trailers aaa111 deliver implement --items AC-1)"'
                ),
                (
                    "wio trailers aaa111 deliver review --result pass "
                    "--judge agent --cite AC-1=pass"
                ),
                "wio trailers check --require commit-msg.txt",
                "wio trailers check --ref-range main..HEAD",
                "wio trailers fold block main..HEAD",
                "printf 'Summary\\n' | wio trailers fold body main..HEAD",
            ),
            files=(_COMMIT_MSG_FILE,),
        ),
    ),
}


def engine_examples() -> tuple[DescribeExample, ...]:
    """Return the end-to-end example(s) for `wio describe --example`.

    Returns:
        Non-empty tuple of deterministic, timestamp-free examples.
    """
    return (
        DescribeExample(
            title="End-to-end wio project workflow",
            commands=(
                "wio lock",
                "wio check",
                "wio trailers none  # prints: Wio-Work: none",
                (
                    "git commit -m 'chore: bootstrap wio project' "
                    '-m "$(wio trailers none)"'
                ),
                'wio contracts new feature --title "Sample feature" --root docs',
                (
                    "git commit -m 'docs: add sample contract' "
                    '-m "$(wio trailers none)"'
                ),
                "wio next",
                "wio context aaa111 deliver implement",
                "wio trailers aaa111 deliver implement --items AC-1",
                (
                    "git commit -m 'feat: implement sample' "
                    '-m "$(wio trailers aaa111 deliver implement --items AC-1)"'
                ),
                (
                    "printf 'feat: implement sample\\n\\n"
                    "Wio-Work: aaa111\\nWio-Action: deliver\\n"
                    "Wio-Pipeline: implement, review\\n"
                    "Wio-Stage: implement\\nWio-Items: AC-1\\n' "
                    "| wio trailers check --require -"
                ),
                (
                    "trailers=$(wio trailers aaa111 deliver review --result pass "
                    "--judge agent --cite AC-1=pass)"
                ),
                'git commit --allow-empty -m "chore: review sample" -m "$trailers"',
                "git rm .agents/wio/works/sample/README.md",
                (
                    "git commit -m 'chore: retire sample Work' "
                    '-m "$(wio trailers none)"'
                ),
            ),
            files=_PROJECT_FILES,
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
    return _COMMAND_EXAMPLES[name]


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
