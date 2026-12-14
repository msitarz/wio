# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe.delivery` and `DescribeSpec` flags (AC-5)."""

import argparse
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, override

import pytest

from tests.fakes import FakeEnvironment, value_or_raise
from tests.unit.fakes import (
    ROOT,
    FakeDirectories,
    FakeRepository,
    FakeStdio,
    MemoryFileSystem,
)
from wio.describe import describe
from wio.describe.delivery import (
    DEFAULT_SIZE_THRESHOLD,
    DeliveryTarget,
    DescribeSettings,
    ExplicitFileTarget,
    InlineTarget,
    TempFileTarget,
    deliver_output,
    has_harness_session,
    read_describe_settings,
    resolve_delivery_target,
)
from wio.errors import WioError
from wio.models.config import Harness, Log


@dataclass
class _FailingWriteFileSystem(MemoryFileSystem):
    """`MemoryFileSystem` whose `write_text` can raise an `OSError`."""

    write_error: OSError | None = None

    @override
    def write_text(self, path: Path, text: str) -> None:
        """Raise `write_error` if configured, otherwise store `text`."""
        if self.write_error is not None:
            raise self.write_error
        super().write_text(path, text)


@dataclass
class _FailingTempDirectories(FakeDirectories):
    """`FakeDirectories` whose `temp_dir` can raise an `OSError`."""

    home: Path | Exception = field(default_factory=lambda: Path("/home/wio"))
    temp_result: Path | Exception = Path("/tmp")

    @override
    def temp_dir(self) -> Path:
        """Return the configured path or raise the configured `OSError`."""
        self.reads.append("temp_dir")
        return value_or_raise(self.temp_result)


@dataclass(frozen=True, kw_only=True)
class _TargetCase:
    """Parametrized case for `resolve_delivery_target`."""

    name: str
    output: str | Literal[False] | None = False
    inline: bool = False
    output_bytes: int
    harness_detected: bool = False
    expected: DeliveryTarget


def _stdio() -> tuple[FakeStdio, io.StringIO]:
    """Create a `FakeStdio` paired with its typed `StringIO` stdout buffer."""
    stdout = io.StringIO()
    return FakeStdio(stdout=stdout), stdout


def test_read_describe_settings_falls_back_outside_repo_and_on_broken_config() -> None:
    """AC-5: repo-free, missing, malformed, or invalid config uses 4096 and defaults."""
    # Given a repository raising RuntimeError, missing config, malformed TOML,
    # and invalid bundle.size_threshold / log.harnesses values
    config_path = ROOT / ".agents/wio/config.toml"
    cases = [
        (FakeRepository(top=None), MemoryFileSystem()),
        (FakeRepository(), MemoryFileSystem()),
        (FakeRepository(), MemoryFileSystem({config_path: "not = [toml"})),
        (
            FakeRepository(),
            MemoryFileSystem(
                {
                    config_path: (
                        "[bundle]\nsize_threshold = true\n\n"
                        "[log.harnesses]\nbad_type = 1\n"
                        "[log.harnesses.empty_session]\nsession = []\n"
                        "[log.harnesses.bad_parent]\nsession = ['S']\nparent = 2\n"
                    )
                }
            ),
        ),
        (
            FakeRepository(),
            MemoryFileSystem(
                {
                    config_path: (
                        "[bundle]\nsize_threshold = 'big'\n[log]\nharnesses = 1\n"
                    )
                }
            ),
        ),
        (FakeRepository(), MemoryFileSystem({config_path: "log = 1\n"})),
    ]

    # When read_describe_settings runs in each state
    results = [read_describe_settings(repo, files) for repo, files in cases]

    # Then threshold defaults to 4096 and harnesses match Log().harnesses
    for result in results:
        assert result.threshold == DEFAULT_SIZE_THRESHOLD == 4096
        assert result.harnesses == Log().harnesses


def test_read_describe_settings_reads_configured_threshold_and_harnesses() -> None:
    """AC-5: valid `.agents/wio/config.toml` supplies threshold and custom harnesses."""
    # Given a repository with bundle.size_threshold and [log.harnesses.custom]
    config_path = ROOT / ".agents/wio/config.toml"
    files = MemoryFileSystem(
        {
            config_path: (
                "[bundle]\nsize_threshold = 256\n\n"
                '[log.harnesses.custom]\nsession = ["CUSTOM_SESSION"]\n'
            )
        }
    )

    # When read_describe_settings runs
    settings = read_describe_settings(FakeRepository(), files)

    # Then threshold and merged harnesses reflect the readable config
    assert settings.threshold == 256
    assert "custom" in settings.harnesses
    assert settings.harnesses["custom"] == Harness(session=("CUSTOM_SESSION",))
    assert "claude-code" in settings.harnesses


def test_has_harness_session_detects_single_and_ambiguous_harnesses() -> None:
    """AC-5: any matching harness session variable (even with `none` pref) is True."""
    # Given environments with no session var, one built-in var, custom var,
    # and multiple vars with WIO_PREFER_HARNESS=none
    harnesses = {**Log().harnesses, "custom": Harness(session=("CUSTOM_SESSION",))}
    human = FakeEnvironment(ROOT, {})
    empty_value = FakeEnvironment(ROOT, {"CLAUDE_CODE_SESSION_ID": ""})
    custom = FakeEnvironment(ROOT, {"CUSTOM_SESSION": "c1"})
    ambiguous = FakeEnvironment(
        ROOT,
        {
            "CLAUDE_CODE_SESSION_ID": "s1",
            "CODEX_THREAD_ID": "t1",
            "WIO_PREFER_HARNESS": "none",
        },
    )

    # When has_harness_session checks each environment
    results = (
        has_harness_session(harnesses, human),
        has_harness_session(harnesses, empty_value),
        has_harness_session(harnesses, custom),
        has_harness_session(harnesses, ambiguous),
    )

    # Then human callers return False and all harness callers return True
    assert results == (False, True, True, True)


@pytest.mark.parametrize(
    "case",
    [
        _TargetCase(name="human_default", output_bytes=5000, expected=InlineTarget()),
        _TargetCase(
            name="harness_at_threshold",
            output_bytes=4096,
            harness_detected=True,
            expected=InlineTarget(),
        ),
        _TargetCase(
            name="harness_above_threshold",
            output_bytes=4097,
            harness_detected=True,
            expected=TempFileTarget("config", "text"),
        ),
        _TargetCase(
            name="explicit_inline_override",
            inline=True,
            output_bytes=9999,
            harness_detected=True,
            expected=InlineTarget(),
        ),
        _TargetCase(
            name="bare_output",
            output=None,
            output_bytes=10,
            expected=TempFileTarget("config", "text"),
        ),
        _TargetCase(
            name="explicit_output_path",
            output="out.txt",
            output_bytes=10,
            expected=ExplicitFileTarget("out.txt"),
        ),
    ],
    ids=lambda c: c.name,
)
def test_resolve_delivery_target_selects_expected_variant(case: _TargetCase) -> None:
    """AC-5: target resolution handles threshold, caller type, and explicit flags."""
    # Given a combination of caller detection, byte size, threshold, and CLI flags
    settings = DescribeSettings(threshold=4096, harnesses=Log().harnesses)

    # When resolve_delivery_target decides the target
    target = resolve_delivery_target(
        output=case.output,
        inline=case.inline,
        output_bytes=case.output_bytes,
        settings=settings,
        harness_detected=case.harness_detected,
        label="config",
        output_format="text",
    )

    # Then it returns the matching InlineTarget, TempFileTarget, or ExplicitFileTarget
    assert target == case.expected


def test_deliver_output_writes_files_and_raises_wio_error_when_unwritable() -> None:
    """AC-5: `deliver_output` writes temp/explicit files or raises `WioError`."""
    # Given inline, temp-file, explicit-file, and failing write/temp_dir ports
    inline_io, inline_out = _stdio()
    inline_files = MemoryFileSystem()
    dirs = FakeDirectories(home=Path("/home/wio"), temporary=Path("/tmp"))

    temp_io, temp_out = _stdio()
    temp_files = MemoryFileSystem()
    explicit_io, explicit_out = _stdio()
    explicit_files = MemoryFileSystem()

    bad_temp_io, bad_temp_out = _stdio()
    bad_temp_dirs = _FailingTempDirectories(
        temp_result=PermissionError(13, "Permission denied", "/bad-tmp")
    )
    bad_write_io, bad_write_out = _stdio()
    bad_write_files = _FailingWriteFileSystem(
        write_error=PermissionError(13, "Permission denied", "locked.txt")
    )

    # When deliver_output runs for each target
    deliver_output(
        "inline\n",
        InlineTarget(),
        stdio=inline_io,
        files=inline_files,
        directories=dirs,
    )
    deliver_output(
        '{"ok": true}\n',
        TempFileTarget("config", "json"),
        stdio=temp_io,
        files=temp_files,
        directories=dirs,
    )
    deliver_output(
        "explicit\n",
        ExplicitFileTarget("dir/out.txt"),
        stdio=explicit_io,
        files=explicit_files,
        directories=dirs,
    )
    with pytest.raises(WioError, match=re.escape("/bad-tmp")) as temp_exc:
        deliver_output(
            "fail\n",
            TempFileTarget("config", "text"),
            stdio=bad_temp_io,
            files=MemoryFileSystem(),
            directories=bad_temp_dirs,
        )
    with pytest.raises(WioError, match=re.escape("locked.txt")) as write_exc:
        deliver_output(
            "fail\n",
            ExplicitFileTarget("locked.txt"),
            stdio=bad_write_io,
            files=bad_write_files,
            directories=dirs,
        )

    # Then valid writes print the path or inline text, and OSError raises WioError
    # naming the path with empty stdout
    assert inline_out.getvalue() == "inline\n"
    assert inline_files.files == {}

    temp_printed = temp_out.getvalue().strip()
    assert temp_printed.startswith("/tmp/wio/describe/config-")
    assert temp_printed.endswith(".json")
    assert temp_files.files[Path(temp_printed)] == '{"ok": true}\n'

    assert explicit_out.getvalue() == "dir/out.txt\n"
    assert explicit_files.files[Path("dir/out.txt")] == "explicit\n"

    assert temp_exc.value is not None
    assert write_exc.value is not None
    assert bad_temp_out.getvalue() == ""
    assert bad_write_out.getvalue() == ""


def test_describe_spec_rejects_mutually_exclusive_and_empty_output_flags() -> None:
    """AC-5: `DescribeSpec` rejects `--output` + `--inline` and `--output ''`."""
    # Given DescribeSpec configured on an ArgumentParser
    parser = argparse.ArgumentParser(prog="wio describe")
    describe().configure(parser)

    # When parsing ["--output", "--inline"] and ["--output", ""]
    with pytest.raises(SystemExit) as exclusive_exit:
        parser.parse_args(["--output", "--inline"])
    with pytest.raises(SystemExit) as empty_exit:
        parser.parse_args(["--output", ""])

    # Then argparse exits with usage code 2
    assert exclusive_exit.value.code == 2
    assert empty_exit.value.code == 2
