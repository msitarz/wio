# SPDX-License-Identifier: Apache-2.0
"""Unit tests for `wio.init` CLI spec, minimal config, and `InitCommand`."""

import io
from argparse import ArgumentParser, Namespace
from pathlib import Path

import pytest

from tests.fakes import FakeEnvironment
from tests.unit.config.fakes import load_text
from tests.unit.fakes import ROOT, FakeRepository, FakeStdio, MemoryFileSystem
from wio.cli.table import COMMANDS
from wio.describe import describe_command
from wio.env.adapters import ProcessEnvironment
from wio.errors import WioError
from wio.formats import decode_toml
from wio.init import (
    CLAUDE_SKILLS_DIR,
    CONFIG_PATH,
    STARTER_SKILL_NAMES,
    STARTER_SKILLS_DIR,
    InitCommand,
    InitSpec,
    describe,
    minimal_config,
    starter_skills,
)
from wio.io.adapters import GitRepository, LocalFileSystem


def test_describe_returns_init_spec_and_rejects_unsupported_flags() -> None:
    """`describe()` returns `InitSpec` whose parser rejects unsupported options."""
    # Given the `wio.init` command descriptor and an empty subparser
    spec = describe()
    parser = ArgumentParser(prog="wio init")

    # When `configure` attaches options to the parser
    spec.configure(parser)

    # Then the spec is named `init` and rejects unsupported flags like `--force`
    assert isinstance(spec, InitSpec)
    assert spec.name == "init"
    assert spec.help
    for flag in ("--migrate", "--force", "--json"):
        with pytest.raises(SystemExit) as exit_info:
            parser.parse_args([flag])
        assert exit_info.value.code == 2


def test_init_is_wired_in_cli_table_and_describe_registry() -> None:
    """AC-3: `init` entry in `COMMANDS` wires `InitCommand` and is described."""
    # Given the CLI command table entry for `init`
    (entry,) = (item for item in COMMANDS if item.package == "init")

    # When its spec is described, its command is wired, and `describe_command` runs
    spec = entry.describe()
    command = entry.wire()
    description = describe_command("init")

    # Then the spec, wired `InitCommand`, and offline description match AC-3
    assert isinstance(spec, InitSpec)
    assert isinstance(command, InitCommand)
    assert isinstance(command.repository, GitRepository)
    assert isinstance(command.files, LocalFileSystem)
    assert isinstance(command.environment, ProcessEnvironment)
    assert description.name == "init"
    assert any(
        form.usage == "wio init [--no-skills | --skills-symlink-claude]"
        for form in description.forms
    )
    assert any("Never overwrites" in inv for inv in description.invariants)


def test_minimal_config_is_deterministic_with_lf_and_single_newline() -> None:
    """AC-1: `minimal_config()` is deterministic with LF and one trailing newline."""
    # Given repeated calls to `minimal_config`

    # When `minimal_config` runs twice and is decoded as TOML
    first = minimal_config()
    second = minimal_config()
    parsed = decode_toml(first)

    # Then both outputs are byte-identical UTF-8, LF-only, ending in one newline
    assert first == second
    assert first.encode("utf-8") == second.encode("utf-8")
    assert "\r" not in first
    assert first.endswith("\n")
    assert not first.endswith("\n\n")
    assert sorted(parsed) == ["actions", "stages", "works"]
    assert parsed["works"] == {
        "defaults": {"actions": {"deliver": ["implement", "review"]}}
    }


def test_minimal_config_passes_config_check_with_zero_diagnostics() -> None:
    """AC-1: generated config passes `load_config` with zero diagnostics."""
    # Given `minimal_config()` text in an in-memory repository
    text = minimal_config()

    # When `load_config` checks the generated config with all default checks
    loaded = load_text(text)

    # Then it loads cleanly with zero diagnostics and declares A-1 workflow items
    assert loaded.diagnostics == ()
    assert loaded.config is not None
    assert "deliver" in loaded.config.actions
    assert loaded.config.actions["deliver"].description
    implement = loaded.config.stages["implement"]
    review = loaded.config.stages["review"]
    assert implement.goal
    assert review.gate is True
    assert review.session == "fresh"
    assert review.goal
    assert loaded.config.works.defaults.actions["deliver"] == ("implement", "review")


def test_init_command_writes_minimal_config_and_prints_confirmation() -> None:
    """AC-2: `no_skills=True` writes only config and prints one line."""
    # Given an initialized repository with no `.agents/wio/config.toml`
    files = MemoryFileSystem()
    out, err = io.StringIO(), io.StringIO()
    stdio = FakeStdio(stdout=out, stderr=err)
    command = InitCommand(FakeRepository(), files, FakeEnvironment(ROOT))

    # When `InitCommand.run` executes with `no_skills=True`
    code = command.run(Namespace(no_skills=True, skills_symlink_claude=False), stdio)

    # Then it returns 0, writes minimal_config, and prints one line naming the path
    assert code == 0
    assert list(files.files) == [ROOT / CONFIG_PATH]
    assert files.files[ROOT / CONFIG_PATH] == minimal_config()
    stdout = out.getvalue()
    assert stdout == f"Initialized {CONFIG_PATH}.\n"
    assert err.getvalue() == ""


def _run_conflict_case(
    existing_files: dict[Path, str],
    existing_links: set[Path],
    *,
    symlink_flag: bool,
    expected_match: str,
) -> None:
    """Assert `InitCommand.run` fails with `WioError` and performs no writes."""
    snapshot = dict(existing_files)
    files = MemoryFileSystem(files=dict(existing_files), links=set(existing_links))
    out = io.StringIO()
    stdio = FakeStdio(stdout=out)
    command = InitCommand(FakeRepository(), files, FakeEnvironment(ROOT))
    with pytest.raises(WioError, match=expected_match):
        command.run(
            Namespace(no_skills=False, skills_symlink_claude=symlink_flag), stdio
        )
    assert files.files == snapshot
    assert files.links == existing_links
    assert files.symlink_targets == {}
    assert out.getvalue() == ""


@pytest.mark.parametrize(
    ("existing_files", "existing_links"),
    [
        pytest.param({ROOT / CONFIG_PATH: "# existing\n"}, set(), id="regular-file"),
        pytest.param(
            {ROOT / CONFIG_PATH / "nested.toml": "x\n"}, set(), id="directory"
        ),
        pytest.param(
            {ROOT / CONFIG_PATH: "# linked\n"},
            {ROOT / CONFIG_PATH},
            id="valid-symlink",
        ),
        pytest.param({}, {ROOT / CONFIG_PATH}, id="broken-symlink"),
    ],
)
def test_init_command_refuses_existing_file_dir_or_symlink(
    existing_files: dict[Path, str], existing_links: set[Path]
) -> None:
    """AC-2: `InitCommand` raises `WioError` when `.agents/wio/config.toml` exists."""
    # Given `.agents/wio/config.toml` already present as file, dir, or symlink
    # When `InitCommand.run` executes
    # Then it leaves existing paths untouched and writes nothing to stdout
    _run_conflict_case(
        existing_files,
        existing_links,
        symlink_flag=False,
        expected_match=r"\.agents/wio/config\.toml",
    )


def test_init_command_refuses_outside_git_repository() -> None:
    """AC-2: `InitCommand` raises `WioError` outside a git repository."""
    # Given a Repository whose root() raises RuntimeError
    files = MemoryFileSystem()
    out = io.StringIO()
    stdio = FakeStdio(stdout=out)
    command = InitCommand(
        FakeRepository(top=None, message="not inside a git repository: /tmp/other"),
        files,
        FakeEnvironment(ROOT),
    )

    # When `InitCommand.run` executes
    with pytest.raises(WioError, match="not inside a git repository"):
        command.run(Namespace(no_skills=False, skills_symlink_claude=False), stdio)

    # Then it writes no files and produces no stdout
    assert files.files == {}
    assert out.getvalue() == ""


def test_init_command_scaffolds_config_and_four_starter_skills() -> None:
    """AC-1: default `InitCommand.run` writes config and all four starter skills."""
    # Given an empty repository with no harness session variable
    files = MemoryFileSystem()
    out, err = io.StringIO(), io.StringIO()
    stdio = FakeStdio(stdout=out, stderr=err)
    command = InitCommand(FakeRepository(), files, FakeEnvironment(ROOT))
    expected_skills = starter_skills()

    # When `InitCommand.run` executes with default flags
    code = command.run(Namespace(no_skills=False, skills_symlink_claude=False), stdio)

    # Then config and four skills are written and reported in sorted order
    assert code == 0
    assert err.getvalue() == ""
    assert files.links == set()
    assert files.files[ROOT / CONFIG_PATH] == minimal_config()
    for skill in expected_skills:
        assert files.files[ROOT / skill.path] == skill.content
    assert out.getvalue().splitlines() == [
        f"Initialized {CONFIG_PATH}.",
        *(
            f"Initialized {STARTER_SKILLS_DIR}/{name}/SKILL.md."
            for name in STARTER_SKILL_NAMES
        ),
    ]


def test_init_command_no_skills_writes_only_config_even_in_claude() -> None:
    """AC-2: `no_skills=True` writes only config and suppresses Claude symlinks."""
    # Given an empty repository with `CLAUDE_CODE_SESSION_ID` set
    files = MemoryFileSystem()
    out, err = io.StringIO(), io.StringIO()
    stdio = FakeStdio(stdout=out, stderr=err)
    env = FakeEnvironment(ROOT, {"CLAUDE_CODE_SESSION_ID": "s1"})
    command = InitCommand(FakeRepository(), files, env)

    # When `InitCommand.run` executes with `no_skills=True`
    code = command.run(Namespace(no_skills=True, skills_symlink_claude=False), stdio)

    # Then only `.agents/wio/config.toml` is written and printed
    assert code == 0
    assert list(files.files) == [ROOT / CONFIG_PATH]
    assert files.links == set()
    assert out.getvalue() == f"Initialized {CONFIG_PATH}.\n"
    assert err.getvalue() == ""


@pytest.mark.parametrize(
    ("env_vars", "symlink_flag", "expect_symlinks"),
    [
        pytest.param({}, True, True, id="explicit-flag"),
        pytest.param({"CLAUDE_CODE_SESSION_ID": "s1"}, False, True, id="claude-env"),
        pytest.param(
            {"CLAUDE_CODE_SESSION_ID": "s1", "ANTIGRAVITY_CONVERSATION_ID": "a1"},
            False,
            False,
            id="nested-ambiguous",
        ),
        pytest.param(
            {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "ANTIGRAVITY_CONVERSATION_ID": "a1",
                "WIO_PREFER_HARNESS": "antigravity",
            },
            False,
            False,
            id="nested-prefer-antigravity",
        ),
        pytest.param(
            {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "ANTIGRAVITY_CONVERSATION_ID": "a1",
                "WIO_PREFER_HARNESS": "claude-code",
            },
            False,
            True,
            id="nested-prefer-claude",
        ),
        pytest.param(
            {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "CODEX_THREAD_ID": "t1",
                "WIO_PREFER_HARNESS": "claude-code",
            },
            False,
            True,
            id="codex-nested-prefer-claude",
        ),
    ],
)
def test_init_command_symlinks_claude_via_flag_or_harness_preference(
    env_vars: dict[str, str], *, symlink_flag: bool, expect_symlinks: bool
) -> None:
    """AC-3: explicit flag or resolved `claude-code` creates relative symlinks."""
    # Given an empty repository under flag, `CLAUDE_CODE_SESSION_ID`, or nested envs
    files = MemoryFileSystem()
    out, err = io.StringIO(), io.StringIO()
    stdio = FakeStdio(stdout=out, stderr=err)
    command = InitCommand(FakeRepository(), files, FakeEnvironment(ROOT, env_vars))

    # When `InitCommand.run` executes
    code = command.run(
        Namespace(no_skills=False, skills_symlink_claude=symlink_flag), stdio
    )

    # Then `.claude/skills/<name> -> ../../.agents/skills/<name>` follows AC-3
    from wio.init import command as init_command

    assert "Log" not in vars(init_command)
    assert code == 0
    assert err.getvalue() == ""
    expected_lines = [
        f"Initialized {CONFIG_PATH}.",
        *(
            f"Initialized {STARTER_SKILLS_DIR}/{name}/SKILL.md."
            for name in STARTER_SKILL_NAMES
        ),
    ]
    if expect_symlinks:
        for name in STARTER_SKILL_NAMES:
            link_path = ROOT / CLAUDE_SKILLS_DIR / name
            assert files.symlink_targets[link_path] == Path(
                f"../../.agents/skills/{name}"
            )
            expected_lines.append(
                f"Symlinked {CLAUDE_SKILLS_DIR}/{name} -> ../../.agents/skills/{name}."
            )
    else:
        assert files.symlink_targets == {}
        assert files.links == set()
    assert out.getvalue().splitlines() == expected_lines


@pytest.mark.parametrize(
    ("existing_files", "existing_links", "symlink_flag", "expected_match"),
    [
        pytest.param(
            {ROOT / ".agents": "file"},
            set(),
            False,
            r"\.agents",
            id="agents-parent-file",
        ),
        pytest.param(
            {},
            {ROOT / ".agents" / "wio"},
            False,
            r"\.agents/wio",
            id="agents-wio-parent-symlink",
        ),
        pytest.param(
            {ROOT / ".agents" / "skills": "file"},
            set(),
            False,
            r"\.agents/skills",
            id="agents-skills-parent-file",
        ),
        pytest.param(
            {ROOT / ".agents" / "skills" / "wio-guide": "file"},
            set(),
            False,
            r"\.agents/skills/wio-guide",
            id="skill-target-file",
        ),
        pytest.param(
            {},
            {ROOT / ".agents" / "skills" / "wio-guide"},
            False,
            r"\.agents/skills/wio-guide",
            id="skill-target-broken-symlink",
        ),
        pytest.param(
            {ROOT / ".claude": "file"},
            set(),
            True,
            r"\.claude",
            id="claude-parent-file",
        ),
        pytest.param(
            {},
            {ROOT / ".claude" / "skills"},
            True,
            r"\.claude/skills",
            id="claude-skills-parent-symlink",
        ),
        pytest.param(
            {ROOT / ".claude" / "skills" / "wio-analyse" / "SKILL.md": "x"},
            set(),
            True,
            r"\.claude/skills/wio-analyse",
            id="claude-skill-target-dir",
        ),
        pytest.param(
            {},
            {ROOT / ".claude" / "skills" / "wio-analyse"},
            True,
            r"\.claude/skills/wio-analyse",
            id="claude-skill-target-broken-symlink",
        ),
    ],
)
def test_init_command_refuses_skill_parent_and_claude_conflicts_before_writes(
    existing_files: dict[Path, str],
    existing_links: set[Path],
    *,
    symlink_flag: bool,
    expected_match: str,
) -> None:
    """AC-4: conflicts on planned targets or parents abort before any write."""
    # Given pre-existing skill targets, non-directory parents, or Claude conflicts
    # When `InitCommand.run` executes
    # Then `WioError` names the conflicting path with zero writes
    _run_conflict_case(
        existing_files,
        existing_links,
        symlink_flag=symlink_flag,
        expected_match=expected_match,
    )


def test_init_command_ignores_claude_conflicts_when_symlinking_disabled() -> None:
    """AC-4: disabled symlinking ignores `.claude/` conflicts."""
    # Given a conflicting `.claude` regular file and no Claude harness env
    claude_file = ROOT / ".claude"
    files = MemoryFileSystem(files={claude_file: "not a dir"})
    out = io.StringIO()
    command = InitCommand(FakeRepository(), files, FakeEnvironment(ROOT))

    # When `InitCommand.run` executes without `--skills-symlink-claude`
    code = command.run(
        Namespace(no_skills=False, skills_symlink_claude=False), FakeStdio(stdout=out)
    )

    # Then initialization succeeds and leaves `.claude` untouched
    assert code == 0
    assert files.files[claude_file] == "not a dir"
    assert files.files[ROOT / CONFIG_PATH] == minimal_config()


def test_init_spec_accepts_new_flags_and_rejects_mutually_exclusive_combo() -> None:
    """AC-4: `InitSpec` defines `--no-skills` and `--skills-symlink-claude`."""
    # Given `InitSpec.configure` attached to an `ArgumentParser`
    parser = ArgumentParser(prog="wio init")
    describe().configure(parser)

    # When each flag is parsed alone and both are passed together
    no_skills_args = parser.parse_args(["--no-skills"])
    symlink_args = parser.parse_args(["--skills-symlink-claude"])
    with pytest.raises(SystemExit) as exit_info:
        parser.parse_args(["--no-skills", "--skills-symlink-claude"])

    # Then each flag works individually and argparse rejects the combination with 2
    assert no_skills_args.no_skills is True
    assert no_skills_args.skills_symlink_claude is False
    assert symlink_args.no_skills is False
    assert symlink_args.skills_symlink_claude is True
    assert exit_info.value.code == 2
