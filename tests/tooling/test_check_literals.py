# SPDX-License-Identifier: Apache-2.0
"""Tooling tests for `scripts/check_literals.py` and its `prek.toml` hook."""

import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.check_literals import check_paths, main

if TYPE_CHECKING:
    import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_single_use_inlines_and_mirrored_aliases_pass(tmp_path: Path) -> None:
    """Single-use inline `Literal`s, singletons, and `.py`/`.pyi` aliases pass."""
    # Given a package with a mirrored type alias, a single-use inline Literal,
    # and repeated single-value sentinel Literals
    (tmp_path / "mod.py").write_text(
        "from typing import Literal\n"
        'type Mode = Literal["a", "b"]\n'
        'def f(x: Literal["x", "y"], y: Literal[False]) -> None: ...\n',
        encoding="utf-8",
    )
    (tmp_path / "mod.pyi").write_text(
        "from typing import Literal\n"
        'type Mode = Literal["a", "b"]\n'
        "def g(y: Literal[False]) -> None: ...\n",
        encoding="utf-8",
    )

    # When `check_paths` scans the directory
    findings = check_paths([tmp_path], root=tmp_path)

    # Then no violations are reported
    assert findings == []


def test_inline_literal_duplicating_type_alias_is_reported(tmp_path: Path) -> None:
    """An inline `Literal` matching a `type` alias reports the alias to reuse."""
    # Given a named `type` alias in one file and an order-swapped inline
    # `Literal` with the same values in another file
    (tmp_path / "models.py").write_text(
        'from typing import Literal\ntype SessionMode = Literal["any", "fresh"]\n',
        encoding="utf-8",
    )
    (tmp_path / "caller.py").write_text(
        'from typing import Literal\ndef f(s: Literal["fresh", "any"]) -> None: ...\n',
        encoding="utf-8",
    )

    # When `check_paths` scans the directory
    findings = check_paths([tmp_path], root=tmp_path)

    # Then the inline use is flagged with the existing alias name and location
    assert findings == [
        (
            "caller.py:2: inline `Literal['any', 'fresh']` duplicates type alias "
            "`SessionMode` (models.py:2); reuse the alias"
        )
    ]


def test_repeated_inline_literal_across_files_is_reported(tmp_path: Path) -> None:
    """An inline `Literal` repeated across two files reports both locations."""
    # Given two files repeating the same inline multi-value `Literal`
    (tmp_path / "a.py").write_text(
        'from typing import Literal\ndef f(x: Literal["left", "right"]) -> None: ...\n',
        encoding="utf-8",
    )
    (tmp_path / "b.py").write_text(
        'from typing import Literal\ndef g(y: Literal["right", "left"]) -> None: ...\n',
        encoding="utf-8",
    )

    # When `check_paths` scans the directory
    findings = check_paths([tmp_path], root=tmp_path)

    # Then both files are reported with cross-references
    assert findings == [
        (
            "a.py:2: inline `Literal['left', 'right']` is repeated "
            "(also at b.py:2); extract a named `type` alias"
        ),
        (
            "b.py:2: inline `Literal['left', 'right']` is repeated "
            "(also at a.py:2); extract a named `type` alias"
        ),
    ]


def test_repeated_inline_literal_on_same_line_is_reported(tmp_path: Path) -> None:
    """Two identical inline `Literal`s on the same line are both reported."""
    # Given one function signature repeating `Literal["x", "y"]` on one line
    (tmp_path / "same.py").write_text(
        "from typing import Literal\n"
        'def f(a: Literal["x", "y"], b: Literal["x", "y"]) -> None: ...\n',
        encoding="utf-8",
    )

    # When `check_paths` scans the file
    findings = check_paths([tmp_path / "same.py"], root=tmp_path)

    # Then both occurrences are flagged
    assert len(findings) == 2
    assert all(
        "same.py:2:" in line and "also at same.py:2" in line for line in findings
    )


def test_bool_and_int_literals_stay_distinct(tmp_path: Path) -> None:
    """`Literal[True, False]` and `Literal[1, 0]` do not collide as duplicates."""
    # Given one file using bool literals and another using int 0/1 literals
    (tmp_path / "bools.py").write_text(
        "from typing import Literal\ndef f(x: Literal[True, False]) -> None: ...\n",
        encoding="utf-8",
    )
    (tmp_path / "ints.py").write_text(
        "from typing import Literal\ndef g(x: Literal[1, 0]) -> None: ...\n",
        encoding="utf-8",
    )

    # When `check_paths` scans the directory
    findings = check_paths([tmp_path], root=tmp_path)

    # Then no false collision is reported
    assert findings == []


def test_negative_int_literals_are_detected(tmp_path: Path) -> None:
    """Negative integer `Literal` arguments participate in duplicate detection."""
    # Given two files repeating `Literal[-1, 1]`
    (tmp_path / "a.py").write_text(
        "from typing import Literal\ndef f(x: Literal[-1, 1]) -> None: ...\n",
        encoding="utf-8",
    )
    (tmp_path / "b.py").write_text(
        "from typing import Literal\ndef g(y: Literal[1, -1]) -> None: ...\n",
        encoding="utf-8",
    )

    # When `check_paths` scans the directory
    findings = check_paths([tmp_path], root=tmp_path)

    # Then both repeated occurrences are reported
    assert len(findings) == 2
    assert all("Literal[-1, 1]" in line for line in findings)


def test_main_exits_zero_when_clean_and_one_with_stderr_on_violation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`main` returns 0 on clean input and 1 with stderr output on violations."""
    # Given a clean file first, then a violating file added to `tmp_path`
    (tmp_path / "a.py").write_text(
        'from typing import Literal\ndef f(x: Literal["p", "q"]) -> None: ...\n',
        encoding="utf-8",
    )

    # When `main` runs on the clean tree
    clean_code = main([str(tmp_path)])
    clean_io = capsys.readouterr()

    # Then it exits 0 with no output
    assert clean_code == 0
    assert clean_io.out == ""
    assert clean_io.err == ""

    # When a duplicate inline `Literal` is added and `main` runs again
    (tmp_path / "b.py").write_text(
        'from typing import Literal\ndef g(x: Literal["p", "q"]) -> None: ...\n',
        encoding="utf-8",
    )
    fail_code = main([str(tmp_path)])
    fail_io = capsys.readouterr()

    # Then it exits 1 and prints diagnostics to stderr
    assert fail_code == 1
    assert fail_io.out == ""
    assert "Literal['p', 'q']" in fail_io.err


def test_prek_wires_check_literals_and_src_wio_is_clean() -> None:
    """`prek.toml` registers `check-literals` and `src/wio` currently passes it."""
    # Given `prek.toml` local hooks
    prek = tomllib.loads((ROOT / "prek.toml").read_text(encoding="utf-8"))
    local_hooks = [
        hook
        for repo in prek["repos"]
        if repo["repo"] == "local"
        for hook in repo["hooks"]
    ]
    hooks_by_id = {hook["id"]: hook for hook in local_hooks}

    # When `check-literals` is looked up and run on `src/wio`
    hook = hooks_by_id["check-literals"]
    findings = check_paths([ROOT / "src" / "wio"], root=ROOT)

    # Then the hook runs `scripts/check_literals.py` and `src/wio` has no findings
    assert "scripts/check_literals.py" in hook["entry"]
    assert hook["pass_filenames"] is False
    assert findings == []
