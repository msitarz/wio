# SPDX-License-Identifier: Apache-2.0
"""The `wio describe` command handler."""

from typing import TYPE_CHECKING, Literal, cast

from wio.describe.delivery import (
    DEFAULT_SIZE_THRESHOLD,
    DescribeServices,
    DescribeSettings,
    OutputFormat,
    deliver_output,
    has_harness_session,
    read_describe_settings,
    resolve_delivery_target,
)
from wio.describe.examples import command_examples, engine_examples
from wio.describe.registry import describe_command, describe_engine
from wio.describe.render import (
    render_command_json,
    render_command_text,
    render_engine_json,
    render_engine_text,
)
from wio.errors import WioError

if TYPE_CHECKING:
    from argparse import Namespace

    from wio.io.ports import Stdio


class DescribeCommand:
    """Run `wio describe [<command>] [--example] [--json] [--output | --inline]`.

    The engine overview uses installed distribution metadata for its version.
    Descriptions run without requiring a git repository or valid config,
    delivering oversized output to a temporary file for harness callers.
    """

    def __init__(self, services: DescribeServices | None = None) -> None:
        """Store optional ports for best-effort config reads and file delivery.

        Args:
            services: Ports for repo/config inspection and file output. When
                omitted, output is delivered inline to `stdio.stdout`.
        """
        self._services = services

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Render the engine overview or one subcommand and deliver it.

        Args:
            args: Parsed arguments carrying `describe_command`, `example`,
                `json`, `output`, and `inline`.
            stdio: Standard streams to write output to.

        Returns:
            Exit code `0` on success.

        Raises:
            WioError: If `args.describe_command` names an unknown command or
                file delivery fails.
        """
        command: str | None = args.describe_command
        as_json: bool = args.json
        with_example: bool = getattr(args, "example", False)
        rendered, label = _render_description(
            command, as_json=as_json, example=with_example
        )
        self._deliver(
            rendered,
            stdio=stdio,
            label=label,
            output_format="json" if as_json else "text",
            output=cast("str | Literal[False] | None", getattr(args, "output", False)),
            inline=bool(getattr(args, "inline", False)),
        )
        return 0

    def _deliver(
        self,
        rendered: str,
        *,
        stdio: Stdio,
        label: str,
        output_format: OutputFormat,
        output: str | Literal[False] | None,
        inline: bool,
    ) -> None:
        """Deliver `rendered` according to explicit flags or harness threshold."""
        if self._services is None:
            if not inline and output is not False:
                message = "File delivery requires DescribeServices."
                raise WioError(message)
            stdio.stdout.write(rendered)
            return
        if inline or output is not False:
            settings = DescribeSettings(DEFAULT_SIZE_THRESHOLD, {})
            harness_detected = False
        else:
            settings = read_describe_settings(
                self._services.repository, self._services.files
            )
            harness_detected = has_harness_session(
                settings.harnesses, self._services.environment
            )
        target = resolve_delivery_target(
            output=output,
            inline=inline,
            output_bytes=len(rendered.encode("utf-8")),
            settings=settings,
            harness_detected=harness_detected,
            label=label,
            output_format=output_format,
        )
        deliver_output(
            rendered,
            target,
            stdio=stdio,
            files=self._services.files,
            directories=self._services.directories,
        )


def _render_description(
    command: str | None,
    *,
    as_json: bool,
    example: bool,
) -> tuple[str, str]:
    """Render engine or command description and return `(rendered, label)`."""
    if command is None:
        engine = describe_engine()
        examples = engine_examples() if example else ()
        rendered = (
            render_engine_json(engine, examples)
            if as_json
            else render_engine_text(engine, examples)
        )
        return rendered, "engine"
    desc = describe_command(command)
    examples = command_examples(command) if example else ()
    rendered = (
        render_command_json(desc, examples)
        if as_json
        else render_command_text(desc, examples)
    )
    return rendered, command
