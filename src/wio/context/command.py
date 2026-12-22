# SPDX-License-Identifier: Apache-2.0
"""The `wio context` command: what a run writes."""

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from argparse import Namespace
    from collections.abc import Callable

    from wio.context import Compiled, Services
    from wio.formats.delivery import DeliveryTarget, OutputOption
    from wio.io.ports import Stdio


class ContextCommand:
    """The object that `wio.cli` runs for `wio context`."""

    def __init__(
        self, services: Services, compiler: Callable[[str, str, str], Compiled]
    ) -> None:
        """Remember what a run reads and writes through.

        Args:
            services: The ports of the shell.
            compiler: Takes the Work's id, the action and the stage, and returns
                the bundle and the warnings.
        """
        self._services = services
        self._compiler = compiler

    @property
    def services(self) -> Services:
        """What the command reads the project and writes its results through."""
        return self._services

    def run(self, args: Namespace, stdio: Stdio) -> int:
        """Deliver the bundle, report its warnings, and record the stage entry.

        Compilation and lockfile warnings emit before delivery so a delivery
        error does not hide them. For a gate stage, the starting commit and
        dirty flag are read before delivery so a bundle written inside the
        worktree is not counted; gate-read warnings emit after delivery
        succeeds and are omitted if delivery fails. Body-size warnings emit
        only on inline delivery above an explicit configured threshold.
        Automatic harness spill emits a `note:` line on standard error after
        file delivery succeeds and before gate-read warnings.
        Standard output holds the bundle or the file path and a newline. After
        delivery succeeds, one `context` event is written through
        `services.events`.

        Args:
            args: The parsed `work`, `action`, `stage`, `output`, and `inline`.
            stdio: The streams to write to.

        Returns:
            0, also when there are warnings.

        Raises:
            WioError: For what the user must fix, with nothing written to
                standard output. The command catches no error, so any other one
                reaches the command line as a bug.
        """
        compiled = self._compiler(args.work, args.action, args.stage)
        stdio.stderr.writelines(f"warning: {text}\n" for text in compiled.warnings)
        lock_id = self._check_lock(stdio)
        from wio.context.gate_start import read_gate_start
        from wio.formats.delivery import (
            resolve_delivery_target,
            resolve_delivery_thresholds,
        )

        config = self._services.settings.load()
        thresholds = resolve_delivery_thresholds(
            config.bundle,
            config.harnesses,
            config.prefer_harness,
            self._services.environment.get,
        )
        target = resolve_delivery_target(
            output=cast("OutputOption", getattr(args, "output", False)),
            inline=bool(getattr(args, "inline", False)),
            output_bytes=len(compiled.bundle.text.encode("utf-8")),
            thresholds=thresholds,
        )
        stage_config = config.stages.get(args.stage)
        gate = read_gate_start(
            args.action,
            args.stage,
            is_gate=bool(stage_config and stage_config.gate),
            reviewed=self._services.reviewed,
            repository=self._services.repository,
        )
        self._deliver(compiled, target, thresholds.explicit_threshold, stdio)
        stdio.stderr.writelines(f"warning: {text}\n" for text in gate.warnings)
        from wio.context.entry import record_entry

        record_entry(
            args.work,
            args.action,
            args.stage,
            compiled.bundle,
            self._services.events,
            start=gate.start,
            dirty=gate.dirty,
            lock_id=lock_id,
        )
        return 0

    def _deliver(
        self,
        compiled: Compiled,
        target: DeliveryTarget,
        explicit_threshold: int | None,
        stdio: Stdio,
    ) -> None:
        """Write `compiled` to `target`, emitting inline-only size warnings."""
        from wio.formats.delivery import (
            ExplicitFileTarget,
            InlineTarget,
            TempFileTarget,
        )

        match target:
            case InlineTarget():
                from wio.context.size_warning import size_warning

                warning = size_warning(compiled.bundle.size, explicit_threshold)
                if warning is not None:
                    stdio.stderr.write(f"warning: {warning}\n")
                stdio.stdout.write(compiled.bundle.text)
            case TempFileTarget(auto=auto):
                self._write_file(compiled, None, stdio, auto=auto)
            case ExplicitFileTarget(path=dest):
                self._write_file(compiled, dest, stdio)

    def _write_file(
        self, compiled: Compiled, path: str | None, stdio: Stdio, *, auto: bool = False
    ) -> None:
        """Write `compiled.bundle` to a temp or explicit path and print it."""
        from wio.context.delivery import write_bundle
        from wio.formats.delivery import spill_note

        displayed, warnings = write_bundle(
            compiled.bundle,
            path,
            self._services.repository,
            self._services.files,
            self._services.directories,
        )
        stdio.stderr.writelines(f"warning: {text}\n" for text in warnings)
        if auto:
            output_bytes = len(compiled.bundle.text.encode("utf-8"))
            stdio.stderr.write(spill_note(output_bytes, displayed))
        stdio.stdout.write(f"{displayed}\n")

    def _check_lock(self, stdio: Stdio) -> str | None:
        """Run the optional lockfile checker, emit warnings, and return `lock_id`."""
        if self._services.lock is None:
            return None
        lock_id, warnings = self._services.lock.check()
        stdio.stderr.writelines(f"warning: {text}\n" for text in warnings)
        return lock_id
