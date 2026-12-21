# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for self-contained `wio describe` (Work g1ar6y)."""

import json
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel
from tests.sandbox import Sandbox, unreadable

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

_FILE_BLOCK = re.compile(
    r"^File: (?P<path>[^\n]+)\n(?P<fence>`{3,})[^\n]*\n(?P<body>.*?)\n(?P=fence)$",
    re.MULTILINE | re.DOTALL,
)


def _extract_files(text: str) -> dict[str, str]:
    """Extract `File: <path>` fenced blocks from rendered `--example` output."""
    return {
        match.group("path"): match.group("body") + "\n"
        for match in _FILE_BLOCK.finditer(text)
    }


def _reset_extracted_tree(root: Path) -> None:
    """Remove extracted `.agents` and sample message files between command checks."""
    agents_dir = root / ".agents"
    if agents_dir.exists():
        shutil.rmtree(agents_dir)
    commit_msg = root / "commit-msg.txt"
    if commit_msg.exists():
        commit_msg.unlink()


def _check_extracted_files(wio: Wio, files: dict[str, str]) -> None:
    """Run live `wio ... check` commands matching the extracted `files`."""
    checks: tuple[tuple[str, tuple[str, ...]], ...] = (
        (".agents/wio/config.toml", ("config", "check")),
        (".agents/wio/templates/", ("templates", "check")),
        (".agents/wio/works/", ("contracts", "check")),
        (".agents/wio/rules/", ("rules", "check")),
    )
    for prefix, args in checks:
        if any(path.startswith(prefix) for path in files):
            checked = wio.run(args)
            assert checked.exit_code == 0, (checked.stdout, checked.stderr)
    if "commit-msg.txt" in files:
        assert wio.driver.git(["add", "-A"]).exit_code == 0
        checked = wio.run(["trailers", "check", "--require", "commit-msg.txt"])
        assert checked.exit_code == 0, (checked.stdout, checked.stderr)


def _assert_has_project_file_kinds(files: dict[str, str]) -> None:
    """Verify extracted example files cover config, template, contract, and rules."""
    required = {
        "config": ".agents/wio/config.toml",
        "template": ".agents/wio/templates/feature.leaf.md",
        "contract": ".agents/wio/works/sample/README.md",
        "ruleset": ".agents/wio/rules/demo/ruleset.toml",
        "rule": ".agents/wio/rules/demo/DOC001-describe-the-work.md",
    }
    assert set(required.values()) <= files.keys()


@pytest.mark.channels(Channel.CLI)
def test_describe_example_files_pass_all_live_checks(wio: Wio) -> None:
    """AC-1: `File: <path>` blocks from `wio describe --example` pass checks."""
    # Given an empty git repository and `wio describe --example` output
    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    described = wio.run(["describe", "--example"])
    assert described.exit_code == 0
    files = _extract_files(described.stdout)
    _assert_has_project_file_kinds(files)

    # When the File: <path> blocks are extracted and config/templates/contracts/rules
    # checks run
    for path, content in files.items():
        wio.put(path, content.encode("utf-8"))

    # Then every check exits 0
    _check_extracted_files(wio, files)


@pytest.mark.channels(Channel.CLI)
def test_describe_example_repo_reaches_ready_stage_and_valid_trailers(wio: Wio) -> None:
    """AC-1: committing extracted example files reaches a ready stage in `wio next`."""
    # Given the extracted example repository committed with its printed trailers
    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    described = wio.run(["describe", "--example"])
    assert described.exit_code == 0
    files = _extract_files(described.stdout)
    for path, content in files.items():
        wio.put(path, content.encode("utf-8"))
    none_trailer = wio.run(["trailers", "none"])
    assert none_trailer.exit_code == 0, none_trailer.stderr
    assert none_trailer.stdout.strip() in described.stdout
    wio.commit(f"chore: bootstrap example repo\n\n{none_trailer.stdout}")

    # When `wio next` and `wio trailers check` run
    next_run = wio.run(["next", "--json"])
    generated = wio.run(
        ["trailers", "aaa111", "deliver", "implement", "--items", "AC-1"]
    )
    checked = wio.run(
        ["trailers", "check", "--require"],
        stdin=f"feat: implement sample\n\n{generated.stdout}",
    )

    # Then `wio next` proposes the first stage and `wio trailers check` exits 0
    assert next_run.exit_code == 0, next_run.stderr
    steps = json.loads(next_run.stdout)
    assert len(steps) == 1
    assert steps[0]["status"] == "ready"
    assert steps[0]["action"] == "deliver"
    assert steps[0]["stage"] == "implement"
    ctx = wio.run(
        ["context", steps[0]["work_id"], steps[0]["action"], steps[0]["stage"]]
    )
    assert ctx.exit_code == 0, ctx.stderr
    assert generated.exit_code == 0, generated.stderr
    assert checked.exit_code == 0, (checked.stdout, checked.stderr)


def _verify_one_command_example(
    wio: Wio,
    sandbox: Sandbox,
    command: str,
    scaffold_files: dict[str, str],
) -> None:
    """Verify `wio describe <command> --example` against the engine scaffold."""
    text_run = wio.run(["describe", command, "--example"])
    json_run = wio.run(["describe", command, "--example", "--json"])
    assert text_run.exit_code == 0, (command, text_run.stderr)
    assert json_run.exit_code == 0, (command, json_run.stderr)
    assert f"wio {command}" in text_run.stdout
    data = json.loads(json_run.stdout)
    assert data["examples"]
    files = _extract_files(text_run.stdout)
    expected_files = {
        item["path"]: item["content"] for ex in data["examples"] for item in ex["files"]
    }
    assert files == expected_files
    _reset_extracted_tree(sandbox.root)
    merged = {**scaffold_files, **files}
    for path, content in merged.items():
        wio.put(path, content.encode("utf-8"))
    _check_extracted_files(wio, merged)


@pytest.mark.channels(Channel.CLI)
def test_describe_every_command_example_is_valid_and_drift_checked(
    wio: Wio,
    sandbox: Sandbox,
) -> None:
    """AC-2: `wio describe <command> --example` succeeds and passes relevant checks."""
    # Given every command listed by `wio describe --json` and the engine scaffold
    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    overview = wio.run(["describe", "--json"])
    assert overview.exit_code == 0
    commands = [item["name"] for item in json.loads(overview.stdout)["commands"]]
    scaffold = wio.run(["describe", "--example"])
    assert scaffold.exit_code == 0
    scaffold_files = _extract_files(scaffold.stdout)
    _assert_has_project_file_kinds(scaffold_files)

    # When `wio describe <command> --example` runs and extracted snippets are checked
    # Then every command exits 0, references its forms, and passes checks
    for command in commands:
        _verify_one_command_example(wio, sandbox, command, scaffold_files)


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_unknown_command_with_example_exits_2(wio: Wio) -> None:
    """AC-2: `wio describe bogus --example` exits 2 on stderr with empty stdout."""
    # Given an unknown command name `bogus`
    # When `wio describe bogus --example` runs
    result = wio.run(["describe", "bogus", "--example"])

    # Then it exits 2 with `error: unknown command 'bogus'; valid commands are: ...`
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "error: unknown command 'bogus'; valid commands are:" in result.stderr
    assert "config" in result.stderr
    assert "describe" in result.stderr


def _assert_examples_match_text(json_stdout: str, text_stdout: str) -> None:
    """Verify `--example --json` entries match the rendered text output."""
    examples = json.loads(json_stdout)["examples"]
    assert examples
    for item in examples:
        assert set(item.keys()) == {"title", "commands", "files"}
        assert item["title"] in text_stdout
        assert all(cmd in text_stdout for cmd in item["commands"])
    assert _extract_files(text_stdout) == {
        f["path"]: f["content"] for item in examples for f in item["files"]
    }


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_json_omits_examples_unless_example_flag_is_passed(wio: Wio) -> None:
    """AC-3: plain `--json` omits `examples`; `--example --json` includes them."""
    # Given overview and command invocations with and without `--example`
    plain_overview = wio.run(["describe", "--json"])
    ex_overview = wio.run(["describe", "--example", "--json"])
    ex_overview_text = wio.run(["describe", "--example"])
    plain_cmd = wio.run(["describe", "config", "--json"])
    ex_cmd = wio.run(["describe", "config", "--example", "--json"])
    ex_cmd_text = wio.run(["describe", "config", "--example"])

    # When single-line JSON outputs are parsed
    # Then plain JSON omits "examples" and --example JSON matches text examples
    for res in (plain_overview, ex_overview, plain_cmd, ex_cmd):
        assert res.exit_code == 0
        assert res.stdout.count("\n") == 1
    assert "examples" not in json.loads(plain_overview.stdout)
    assert "examples" not in json.loads(plain_cmd.stdout)
    _assert_examples_match_text(ex_overview.stdout, ex_overview_text.stdout)
    _assert_examples_match_text(ex_cmd.stdout, ex_cmd_text.stdout)


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_defines_lifecycle_schema_and_output_shapes_offline(wio: Wio) -> None:
    """AC-4: `wio describe` defines ids, scheduling, Wio-Items, and `next` shapes."""
    # Given `wio describe` text and JSON outputs for config, contracts, next,
    # trailers, and describe
    expected = {
        "config": (
            "after",
            "invalidated_by",
            "@dependencies:<action>",
            "stage_presets",
            "works.defaults.actions",
        ),
        "contracts": (
            "0123456789abcdefghjkmnpqrstvwxyz",
            "collision",
            "Wio-Items",
            "pattern=",
        ),
        "next": (
            "after",
            "invalidated_by",
            "@dependencies:<action>",
            "stage_presets",
            "works.defaults.actions",
            "work_id",
            "blocked_by",
            "follow_up",
            "stage:",
            "status: blocked",
            "status: done",
        ),
        "trailers": ("Wio-Items", "pattern="),
        "describe": (
            "4096",
            "bundle.size_threshold",
            "--example",
            "--output",
            "--inline",
        ),
    }

    # When inspected offline
    # Then all AC-4 terms, invariants, and output shapes are present
    for name, terms in expected.items():
        text_res = wio.run(["describe", name])
        json_res = wio.run(["describe", name, "--json"])
        assert text_res.exit_code == 0
        assert json_res.exit_code == 0
        unescaped_json = json_res.stdout.replace('\\"', '"').replace("\\u003c", "<")
        for term in terms:
            assert term in text_res.stdout, (name, "text", term)
            assert term in unescaped_json, (name, "json", term)


@pytest.mark.channels(Channel.CLI)
def test_describe_harness_receives_file_above_threshold_and_inline_within(
    wio: Wio,
    sandbox: Sandbox,
) -> None:
    """AC-5: harness receives `$TMPDIR/wio/describe/` path only above threshold."""
    # Given a harness session variable (including multi-harness with none preference)
    # and default 4096 vs configured 100 / 100000 thresholds
    temp_root = sandbox.root.parent / "tmp-harness"
    temp_root.mkdir()
    sandbox.env["TMPDIR"] = str(temp_root)
    sandbox.env["CLAUDE_CODE_SESSION_ID"] = "c1"
    sandbox.env["CODEX_SESSION_ID"] = "x1"
    sandbox.env["WIO_PREFER_HARNESS"] = "none"

    # When `wio describe config` and `wio describe init` run
    cfg_text = wio.run(["describe", "config"])
    cfg_json = wio.run(["describe", "config", "--json"])
    init_default = wio.run(["describe", "init"])

    # Then outputs > threshold write `.txt`/`.json` under $TMPDIR/wio/describe/
    # and print only the path, while outputs <= threshold print inline
    for res, ext in ((cfg_text, ".txt"), (cfg_json, ".json")):
        assert res.exit_code == 0
        lines = res.stdout.splitlines()
        assert len(lines) == 1
        written = Path(lines[0])
        assert written.parent == temp_root / "wio" / "describe"
        assert written.suffix == ext
        assert written.is_file()
    assert init_default.exit_code == 0
    assert "wio init -" in init_default.stdout
    assert not any(
        p.name.startswith("init-") for p in (temp_root / "wio" / "describe").iterdir()
    )

    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    wio.put(".agents/wio/config.toml", b"[bundle]\nsize_threshold = 100\n")
    init_low = wio.run(["describe", "init"])
    assert init_low.exit_code == 0
    low_path = Path(init_low.stdout.strip())
    assert low_path.parent == temp_root / "wio" / "describe"
    assert low_path.is_file()

    wio.put(".agents/wio/config.toml", b"[bundle]\nsize_threshold = 100000\n")
    cfg_high = wio.run(["describe", "config"])
    assert cfg_high.exit_code == 0
    assert "wio config -" in cfg_high.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_human_stays_inline_and_bare_output_writes_temp_file(
    wio: Wio,
    sandbox: Sandbox,
) -> None:
    """AC-5: human caller prints inline by default; bare `--output` writes temp file."""
    # Given no harness session variable
    temp_root = sandbox.root.parent / "tmp-human"
    temp_root.mkdir()
    sandbox.env["TMPDIR"] = str(temp_root)

    # When `wio describe config` runs with and without bare `--output`
    inline_run = wio.run(["describe", "config"])
    bare_run = wio.run(["describe", "config", "--output"])

    # Then default stays inline and bare `--output` writes under $TMPDIR/wio/describe/
    assert inline_run.exit_code == 0
    assert "wio config -" in inline_run.stdout
    assert bare_run.exit_code == 0
    lines = bare_run.stdout.splitlines()
    assert len(lines) == 1
    out_path = Path(lines[0])
    assert out_path.parent == temp_root / "wio" / "describe"
    assert out_path.read_text(encoding="utf-8") == inline_run.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_describe_explicit_flags_override_and_invalid_flags_fail_exit_2(
    wio: Wio,
    sandbox: Sandbox,
) -> None:
    """AC-5: `--inline`, `--output <path>`, `--output --inline`, and `--output ''`."""
    # Given any caller environment
    sandbox.env["CLAUDE_CODE_SESSION_ID"] = "c1"

    # When explicit override flags and invalid flag combinations run
    inline_res = wio.run(["describe", "config", "--inline"])
    text_out = wio.run(["describe", "config", "--output", "cfg.txt"])
    json_out = wio.run(["describe", "config", "--json", "--output", "cfg.json"])
    ex_out = wio.run(["describe", "init", "--example", "--output", "ex.txt"])
    conflict = wio.run(["describe", "config", "--output", "nope.txt", "--inline"])
    empty_out = wio.run(["describe", "config", "--output", ""])

    # Then `--inline` and `--output <path>` succeed and invalid forms exit 2
    assert inline_res.exit_code == 0
    assert "wio config -" in inline_res.stdout
    assert (text_out.exit_code, text_out.stdout) == (0, "cfg.txt\n")
    assert wio.read("cfg.txt").decode("utf-8") == inline_res.stdout
    assert (json_out.exit_code, json_out.stdout) == (0, "cfg.json\n")
    assert json.loads(wio.read("cfg.json").decode("utf-8"))["name"] == "config"
    assert (ex_out.exit_code, ex_out.stdout) == (0, "ex.txt\n")
    assert "Examples:" in wio.read("ex.txt").decode("utf-8")
    for invalid in (conflict, empty_out):
        assert invalid.exit_code == 2
        assert invalid.stdout == ""
        assert invalid.stderr
    assert not (sandbox.root / "nope.txt").exists()


@pytest.mark.channels(Channel.CLI)
def test_describe_handles_repo_free_broken_config_and_unwritable_paths(
    wio: Wio,
    sandbox: Sandbox,
) -> None:
    """AC-5: repo-free and malformed config exit 0; unwritable paths exit 2."""
    # Given non-repo cwd, malformed config, and unwritable output path or $TMPDIR
    temp_root = sandbox.root.parent / "tmp-boundary"
    temp_root.mkdir()
    sandbox.env["TMPDIR"] = str(temp_root)

    # When `wio describe config` runs in each boundary condition
    repo_free_human = wio.run(["describe", "config"])
    sandbox.env["CLAUDE_CODE_SESSION_ID"] = "c1"
    repo_free_harness = wio.run(["describe", "config"])

    assert wio.driver.git(["init", "--quiet"]).exit_code == 0
    wio.put(".agents/wio/config.toml", b"not = [valid\n")
    broken_harness = wio.run(["describe", "config"])
    del sandbox.env["CLAUDE_CODE_SESSION_ID"]
    broken_human = wio.run(["describe", "config"])

    unwritable_dir = wio.run(["describe", "config", "--output", str(sandbox.root)])
    closed_tmp = sandbox.root.parent / "closed-tmp"
    closed_tmp.mkdir()
    sandbox.env["TMPDIR"] = str(closed_tmp)
    with unreadable(closed_tmp):
        unwritable_tmp = wio.run(["describe", "config", "--output"])

    # Then repo-free and broken-config exit 0, and unwritable paths exit 2 naming path
    assert repo_free_human.exit_code == 0
    assert "wio config -" in repo_free_human.stdout
    assert repo_free_harness.exit_code == 0
    assert Path(repo_free_harness.stdout.strip()).is_file()
    assert broken_human.exit_code == 0
    assert "wio config -" in broken_human.stdout
    assert broken_harness.exit_code == 0
    assert Path(broken_harness.stdout.strip()).is_file()
    assert (unwritable_dir.exit_code, unwritable_dir.stdout) == (2, "")
    assert str(sandbox.root) in unwritable_dir.stderr
    assert (unwritable_tmp.exit_code, unwritable_tmp.stdout) == (2, "")
    assert str(closed_tmp) in unwritable_tmp.stderr
