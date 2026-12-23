# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.describe.delivery` and `DescribeSpec` flags."""

import argparse
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import override

import pytest

from tests.fakes import value_or_raise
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
    deliver_output,
    read_describe_settings,
)
from wio.errors import WioError
from wio.formats.delivery import ExplicitFileTarget, InlineTarget, TempFileTarget
from wio.models.config import DEFAULT_HARNESSES, Bundle, BundleHarness, Harness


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


def _stdio() -> tuple[FakeStdio, io.StringIO, io.StringIO]:
    """Create a `FakeStdio` paired with typed stdout and stderr buffers."""
    stdout = io.StringIO()
    stderr = io.StringIO()
    return FakeStdio(stdout=stdout, stderr=stderr), stdout, stderr


def test_read_describe_settings_falls_back_outside_repo_and_on_broken_config() -> None:
    """Offline, missing, malformed, or invalid config falls back to defaults."""
    # Given a repository raising RuntimeError, missing config, malformed TOML,
    # and invalid bundle.size_threshold / harnesses values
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
                        "[harnesses]\nbad_type = 1\n"
                        "[harnesses.empty_session]\nsession = []\n"
                        "[harnesses.bad_parent]\nsession = ['S']\nparent = 2\n"
                        "[harnesses.bad_root_type]\nsession = ['S']\nroot = 2\n"
                        "[harnesses.bad_root_item]\nsession = ['S']\nroot = ['R', 1]\n"
                    )
                }
            ),
        ),
        (
            FakeRepository(),
            MemoryFileSystem(
                {
                    config_path: (
                        "harnesses = 1\nprefer_harness = 42\n"
                        "[bundle]\nsize_threshold = 'big'\nharnesses = 1\n"
                    )
                }
            ),
        ),
        (
            FakeRepository(),
            MemoryFileSystem(
                {
                    config_path: (
                        "prefer_harness = [1, 'codex']\n"
                        "[bundle.harnesses]\nbad = 1\n"
                        "[bundle.harnesses.antigravity]\nsize_threshold = true\n"
                        "[bundle.harnesses.codex]\nsize_threshold = 'bad'\n"
                    )
                }
            ),
        ),
        (FakeRepository(), MemoryFileSystem({config_path: "harnesses = 1\n"})),
    ]

    # When read_describe_settings runs in each state
    results = [read_describe_settings(repo, files) for repo, files in cases]

    # Then bundle and harnesses fall back to default Bundle() and DEFAULT_HARNESSES
    assert DEFAULT_SIZE_THRESHOLD == 4096
    for result in results:
        assert result.bundle == Bundle()
        assert result.harnesses == DEFAULT_HARNESSES
        assert result.prefer_harness == ()


def test_read_describe_settings_reads_configured_threshold_and_harnesses() -> None:
    """Valid `.agents/wio/config.toml` supplies thresholds, harnesses, and order."""
    # Given a repo with valid per-harness thresholds, prefer_harness, and an invalid one
    config_path = ROOT / ".agents/wio/config.toml"
    files = MemoryFileSystem(
        {
            config_path: (
                'prefer_harness = ["custom", "antigravity"]\n\n'
                "[bundle]\nsize_threshold = 256\n\n"
                "[bundle.harnesses.antigravity]\nsize_threshold = 8192\n"
                "[bundle.harnesses.codex]\nsize_threshold = 'bad'\n"
                "[bundle.harnesses.custom]\n\n"
                '[harnesses.custom]\nsession = ["CUSTOM_SESSION"]\n'
                '[harnesses.rooted]\nsession = ["ROOTED_SID"]\n'
                'root = ["ROOTED_ROOT"]\n'
            )
        }
    )

    # When read_describe_settings runs
    settings = read_describe_settings(FakeRepository(), files)

    # Then valid entries are kept best-effort while the invalid sibling is skipped
    assert settings.bundle.size_threshold == 256
    assert dict(settings.bundle.harnesses) == {
        "antigravity": BundleHarness(size_threshold=8192),
        "custom": BundleHarness(size_threshold=None),
    }
    assert settings.prefer_harness == ("custom", "antigravity")
    assert settings.harnesses["custom"] == Harness(session=("CUSTOM_SESSION",))
    assert settings.harnesses["rooted"] == Harness(
        session=("ROOTED_SID",), root=("ROOTED_ROOT",)
    )
    assert "claude-code" in settings.harnesses


def test_read_describe_settings_ignores_legacy_log_harness_keys() -> None:
    """AC-5: removed `[log.harnesses]` and `[log] prefer_harness` are ignored."""
    # Given config containing only legacy [log.harnesses] and [log] prefer_harness
    from wio.formats.delivery import resolve_delivery_thresholds

    config_path = ROOT / ".agents/wio/config.toml"
    files = MemoryFileSystem(
        {
            config_path: (
                '[log.harnesses.custom]\nsession = ["CUSTOM_SID"]\n'
                '[log]\nprefer_harness = ["custom"]\n'
            )
        }
    )

    # When read_describe_settings and threshold resolution run with CUSTOM_SID set
    settings = read_describe_settings(FakeRepository(), files)
    thresholds = resolve_delivery_thresholds(
        settings.bundle,
        settings.harnesses,
        settings.prefer_harness,
        {"CUSTOM_SID": "c1"}.get,
    )

    # Then built-in harnesses and empty prefer_harness apply without detection
    assert settings.bundle == Bundle()
    assert settings.harnesses == DEFAULT_HARNESSES
    assert settings.prefer_harness == ()
    assert thresholds.harness_detected is False


def test_deliver_output_writes_files_and_raises_wio_error_when_unwritable() -> None:
    """`deliver_output` writes temp/explicit files or raises `WioError`."""
    # Given inline, temp-file, explicit-file, and failing write/temp_dir ports
    inline_io, inline_out, _ = _stdio()
    inline_files = MemoryFileSystem()
    dirs = FakeDirectories(home=Path("/home/wio"), temporary=Path("/tmp"))

    temp_io, temp_out, temp_err = _stdio()
    temp_files = MemoryFileSystem()
    explicit_io, explicit_out, explicit_err = _stdio()
    explicit_files = MemoryFileSystem()

    bad_temp_io, bad_temp_out, bad_temp_err = _stdio()
    bad_temp_dirs = _FailingTempDirectories(
        temp_result=PermissionError(13, "Permission denied", "/bad-tmp")
    )
    bad_write_io, bad_write_out, bad_write_err = _stdio()
    bad_write_files = _FailingWriteFileSystem(
        write_error=PermissionError(13, "Permission denied", "locked.txt")
    )

    # When deliver_output runs for each target
    deliver_output(
        "inline\n",
        InlineTarget(),
        label="config",
        output_format="text",
        stdio=inline_io,
        files=inline_files,
        directories=dirs,
    )
    deliver_output(
        '{"ok": true}\n',
        TempFileTarget(),
        label="config",
        output_format="json",
        stdio=temp_io,
        files=temp_files,
        directories=dirs,
    )
    deliver_output(
        "explicit\n",
        ExplicitFileTarget("dir/out.txt"),
        label="config",
        output_format="text",
        stdio=explicit_io,
        files=explicit_files,
        directories=dirs,
    )
    with pytest.raises(WioError, match=re.escape("/bad-tmp")) as temp_exc:
        deliver_output(
            "fail\n",
            TempFileTarget(),
            label="config",
            output_format="text",
            stdio=bad_temp_io,
            files=MemoryFileSystem(),
            directories=bad_temp_dirs,
        )
    with pytest.raises(WioError, match=re.escape("locked.txt")) as write_exc:
        deliver_output(
            "fail\n",
            ExplicitFileTarget("locked.txt"),
            label="config",
            output_format="text",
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
    assert temp_err.getvalue() == ""
    assert explicit_err.getvalue() == ""
    assert bad_temp_err.getvalue() == ""
    assert bad_write_err.getvalue() == ""


def test_deliver_output_emits_spill_note_only_for_auto_temp_target() -> None:
    """AC-2: `TempFileTarget(auto=True)` emits UTF-8 byte count on success only."""
    # Given multi-byte UTF-8 output and ports for auto-spill and failing write
    text = '{"label": "café"}\n'
    expected_bytes = len(text.encode("utf-8"))
    dirs = FakeDirectories(home=Path("/home/wio"), temporary=Path("/tmp"))
    auto_io, auto_out, auto_err = _stdio()
    auto_files = MemoryFileSystem()
    fail_io, fail_out, fail_err = _stdio()
    fail_files = _FailingWriteFileSystem(
        write_error=PermissionError(13, "Permission denied", "/tmp/denied.json")
    )

    # When deliver_output succeeds and then fails under TempFileTarget(auto=True)
    deliver_output(
        text,
        TempFileTarget(auto=True),
        label="config",
        output_format="json",
        stdio=auto_io,
        files=auto_files,
        directories=dirs,
    )
    with pytest.raises(WioError):
        deliver_output(
            text,
            TempFileTarget(auto=True),
            label="config",
            output_format="json",
            stdio=fail_io,
            files=fail_files,
            directories=dirs,
        )

    # Then success writes the exact note with UTF-8 bytes and failure writes nothing
    written = auto_out.getvalue().strip()
    assert auto_out.getvalue() == f"{written}\n"
    assert auto_err.getvalue() == (
        f"note: wrote {expected_bytes} bytes to {written} (pass --inline for stdout).\n"
    )
    assert fail_out.getvalue() == ""
    assert fail_err.getvalue() == ""


def test_describe_spec_rejects_mutually_exclusive_and_empty_output_flags() -> None:
    """`DescribeSpec` rejects `--output` + `--inline` and `--output ''`."""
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
