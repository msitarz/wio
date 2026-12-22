# SPDX-License-Identifier: Apache-2.0
"""Acceptance tests for `wio init` end-to-end project initialization."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio
    from tests.sandbox import Sandbox

_STARTER_SKILL_NAMES = (
    "wio-analyse",
    "wio-define-meta",
    "wio-guide",
    "wio-workflow-tune",
)


@pytest.mark.channels(Channel.CLI)
def test_init_creates_config_and_advances_first_work(wio: Wio) -> None:
    """AC-1: `wio init` initializes a project that creates and advances a Work."""
    # Given an empty git repository without `.agents/wio/config.toml`
    wio.driver.git(["init"])
    wio.driver.git(["config", "user.name", "Test"])
    wio.driver.git(["config", "user.email", "test@example.com"])

    # When `wio init` runs followed by config check, contracts new/check, next,
    # context, and trailers
    init_out = wio.run(["init"])
    config_check = wio.run(["config", "check", "--json"])
    new_out = wio.run(["contracts", "new", "--title", "First work", "--json"])
    work_id = json.loads(new_out.stdout)["id"]
    contracts_check = wio.run(["contracts", "check"])
    next_out = wio.run(["next", "--json"])
    context_out = wio.run(["context", work_id, "deliver", "implement"])
    trailers_out = wio.run(["trailers", work_id, "deliver", "implement"])

    # Then `wio init` writes LF config and starter skills, prints confirmation lines,
    # `config check` reports zero diagnostics, and the bare Work advances
    assert init_out.exit_code == 0
    assert init_out.stdout.splitlines() == [
        "Initialized .agents/wio/config.toml.",
        *(
            f"Initialized .agents/skills/{name}/SKILL.md."
            for name in _STARTER_SKILL_NAMES
        ),
    ]
    assert init_out.stderr == ""
    raw_config = wio.read(".agents/wio/config.toml").decode("utf-8")
    assert "\r" not in raw_config
    assert raw_config.endswith("\n")
    assert not raw_config.endswith("\n\n")
    assert config_check.exit_code == 0
    assert json.loads(config_check.stdout) == []
    assert new_out.exit_code == 0
    assert contracts_check.exit_code == 0
    assert next_out.exit_code == 0
    next_items = json.loads(next_out.stdout)
    assert len(next_items) == 1
    assert next_items[0]["work_id"] == work_id
    assert next_items[0]["action"] == "deliver"
    assert next_items[0]["stage"] == "implement"
    assert context_out.exit_code == 0
    assert trailers_out.exit_code == 0
    assert f"Wio-Work: {work_id}" in trailers_out.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    "kind",
    ["regular-file", "directory", "valid-symlink", "broken-symlink"],
)
def test_init_refuses_existing_config_targets(
    wio: Wio, sandbox: Sandbox, channel: Channel, kind: str
) -> None:
    """AC-2: `wio init` exits 2 without modifying an existing file, dir, or symlink."""
    # Given a repository where `.agents/wio/config.toml` already exists
    if channel is Channel.CLI:
        wio.driver.git(["init"])
    target = sandbox.root / ".agents" / "wio" / "config.toml"
    target.parent.mkdir(parents=True, exist_ok=True)
    match kind:
        case "regular-file":
            target.write_text("# existing\n", encoding="utf-8")
        case "directory":
            target.mkdir()
        case "valid-symlink":
            real_file = sandbox.root / "real.toml"
            real_file.write_text("# target\n", encoding="utf-8")
            target.symlink_to(real_file)
        case "broken-symlink":
            target.symlink_to(sandbox.root / "missing.toml")

    # When `wio init` runs
    result = wio.run(["init"])

    # Then it exits 2 naming `.agents/wio/config.toml`, writes no stdout, and leaves
    # the target untouched
    assert result.exit_code == 2
    assert result.stdout == ""
    assert ".agents/wio/config.toml" in result.stderr
    if kind == "regular-file":
        assert target.read_text(encoding="utf-8") == "# existing\n"
    elif kind == "directory":
        assert target.is_dir()
    else:
        assert target.is_symlink()


@pytest.mark.channels(Channel.CLI)
def test_init_refuses_outside_git_repository(wio: Wio, sandbox: Sandbox) -> None:
    """AC-2: `wio init` exits 2 outside a git repository without writing files."""
    # Given a directory outside any git repository
    assert not (sandbox.root / ".git").exists()

    # When `wio init` runs
    result = wio.run(["init"])

    # Then it exits 2 with a repo error, empty stdout, and no `.agents/wio/`
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "git repository" in result.stderr
    assert not (sandbox.root / ".agents" / "wio").exists()


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize("flag", ["--migrate", "--force", "--json"])
def test_init_rejects_unsupported_flags(wio: Wio, flag: str) -> None:
    """AC-2: `wio init` rejects unsupported flags with exit code 2."""
    # Given an unsupported flag passed to `wio init`

    # When `wio init` runs
    result = wio.run(["init", flag])

    # Then argument parsing rejects it with exit 2 and empty stdout
    assert result.exit_code == 2
    assert result.stdout == ""


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_is_discoverable_via_help_and_describe(wio: Wio) -> None:
    """AC-3: `wio init --help`, `wio describe`, and `wio describe init` include init."""
    # Given no repository or config is required

    # When help and describe commands run
    help_run = wio.run(["init", "--help"])
    overview = wio.run(["describe"])
    detail = wio.run(["describe", "init"])

    # Then all exit 0 and describe `init` and its non-overwrite invariant
    assert help_run.exit_code == 0
    assert "config.toml" in help_run.stdout
    assert overview.exit_code == 0
    assert "init" in overview.stdout
    assert detail.exit_code == 0
    assert "wio init" in detail.stdout
    assert "Never overwrites" in detail.stdout


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_scaffolds_starter_skills_by_default(
    wio: Wio, sandbox: Sandbox, channel: Channel
) -> None:
    """AC-1: `wio init` writes config and four starter skills in sorted order."""
    # Given an empty git repository without `.agents/` or Claude env vars
    if channel is Channel.CLI:
        wio.driver.git(["init"])
    sandbox.env.pop("CLAUDE_CODE_SESSION_ID", None)

    # When `wio init` runs
    result = wio.run(["init"])

    # Then config and four skills are created, stdout matches AC-1, and no `.claude/`
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == [
        "Initialized .agents/wio/config.toml.",
        *(
            f"Initialized .agents/skills/{name}/SKILL.md."
            for name in _STARTER_SKILL_NAMES
        ),
    ]
    assert (sandbox.root / ".agents" / "wio" / "config.toml").is_file()
    for name in _STARTER_SKILL_NAMES:
        raw = wio.read(f".agents/skills/{name}/SKILL.md").decode("utf-8")
        assert "\r" not in raw
        assert raw.endswith("\n")
        assert not raw.endswith("\n\n")
    assert not (sandbox.root / ".claude").exists()


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize("claude_env", [False, True], ids=["no-claude", "in-claude"])
def test_init_no_skills_opts_out_and_suppresses_claude_symlinks(
    wio: Wio,
    sandbox: Sandbox,
    channel: Channel,
    *,
    claude_env: bool,
) -> None:
    """AC-2: `wio init --no-skills` writes only config even in Claude Code."""
    # Given an empty git repository with or without `CLAUDE_CODE_SESSION_ID`
    if channel is Channel.CLI:
        wio.driver.git(["init"])
    if claude_env:
        sandbox.env["CLAUDE_CODE_SESSION_ID"] = "session-1"
    else:
        sandbox.env.pop("CLAUDE_CODE_SESSION_ID", None)

    # When `wio init --no-skills` runs
    result = wio.run(["init", "--no-skills"])

    # Then only `.agents/wio/config.toml` is created and printed
    assert result.exit_code == 0
    assert result.stdout == "Initialized .agents/wio/config.toml.\n"
    assert result.stderr == ""
    assert (sandbox.root / ".agents" / "wio" / "config.toml").is_file()
    assert not (sandbox.root / ".agents" / "skills").exists()
    assert not (sandbox.root / ".claude").exists()


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    ("env_updates", "args", "expect_symlinks"),
    [
        pytest.param({}, ["--skills-symlink-claude"], True, id="explicit-flag"),
        pytest.param(
            {"CLAUDE_CODE_SESSION_ID": "s1"}, [], True, id="claude-auto-detect"
        ),
        pytest.param(
            {"CLAUDE_CODE_SESSION_ID": "s1", "ANTIGRAVITY_CONVERSATION_ID": "a1"},
            [],
            False,
            id="nested-unset",
        ),
        pytest.param(
            {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "ANTIGRAVITY_CONVERSATION_ID": "a1",
                "WIO_PREFER_HARNESS": "antigravity",
            },
            [],
            False,
            id="nested-prefer-antigravity",
        ),
        pytest.param(
            {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "ANTIGRAVITY_CONVERSATION_ID": "a1",
                "WIO_PREFER_HARNESS": "claude-code",
            },
            [],
            True,
            id="nested-prefer-claude",
        ),
    ],
)
def test_init_claude_symlinks_flag_auto_detect_preference_and_preserve(
    wio: Wio,
    sandbox: Sandbox,
    channel: Channel,
    env_updates: dict[str, str],
    args: list[str],
    *,
    expect_symlinks: bool,
) -> None:
    """AC-3: flag or resolved `claude-code` creates relative symlinks safely."""
    # Given explicit flag, `CLAUDE_CODE_SESSION_ID`, nested envs, or custom skill
    if channel is Channel.CLI:
        wio.driver.git(["init"])
    for key in (
        "CLAUDE_CODE_SESSION_ID",
        "ANTIGRAVITY_CONVERSATION_ID",
        "WIO_PREFER_HARNESS",
    ):
        sandbox.env.pop(key, None)
    sandbox.env.update(env_updates)
    custom = sandbox.root / ".claude" / "skills" / "custom" / "SKILL.md"
    if expect_symlinks:
        custom.parent.mkdir(parents=True, exist_ok=True)
        custom.write_text("# custom\n", encoding="utf-8")

    # When `wio init` runs
    result = wio.run(["init", *args])

    # Then symlinks match `../../.agents/skills/<name>` and custom skills stay intact
    assert result.exit_code == 0
    assert result.stderr == ""
    expected = [
        "Initialized .agents/wio/config.toml.",
        *(
            f"Initialized .agents/skills/{name}/SKILL.md."
            for name in _STARTER_SKILL_NAMES
        ),
    ]
    if expect_symlinks:
        for name in _STARTER_SKILL_NAMES:
            link = sandbox.root / ".claude" / "skills" / name
            assert link.is_symlink()
            assert link.readlink() == Path(f"../../.agents/skills/{name}")
            assert (link / "SKILL.md").is_file()
            expected.append(
                f"Symlinked .claude/skills/{name} -> ../../.agents/skills/{name}."
            )
        assert custom.read_text(encoding="utf-8") == "# custom\n"
    else:
        assert not (sandbox.root / ".claude").exists()
    assert result.stdout.splitlines() == expected


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_refuses_invalid_flags_and_conflicting_paths_before_writes(
    wio: Wio, sandbox: Sandbox, channel: Channel
) -> None:
    """AC-4: bad flags, skill/parent conflicts, and enabled Claude conflicts fail."""
    # Given mutually exclusive flags or pre-existing conflicting files/dirs/symlinks
    if channel is Channel.CLI:
        wio.driver.git(["init"])
    bad_combo = wio.run(["init", "--no-skills", "--skills-symlink-claude"])
    conflict = sandbox.root / ".agents" / "skills" / "wio-guide"
    conflict.parent.mkdir(parents=True, exist_ok=True)
    conflict.write_text("existing\n", encoding="utf-8")

    # When `wio init` runs
    skill_conflict = wio.run(["init"])
    claude_parent = sandbox.root / ".claude"
    claude_parent.write_text("not a dir\n", encoding="utf-8")
    conflict.unlink()
    claude_conflict = wio.run(["init", "--skills-symlink-claude"])

    # Then it exits 2 with empty stdout and leaves every path untouched
    assert bad_combo.exit_code == 2
    assert bad_combo.stdout == ""
    assert bad_combo.stderr
    assert skill_conflict.exit_code == 2
    assert skill_conflict.stdout == ""
    assert ".agents/skills/wio-guide" in skill_conflict.stderr
    assert not (sandbox.root / ".agents" / "wio" / "config.toml").exists()
    assert claude_conflict.exit_code == 2
    assert claude_conflict.stdout == ""
    assert ".claude" in claude_conflict.stderr
    assert claude_parent.read_text(encoding="utf-8") == "not a dir\n"
    assert not (sandbox.root / ".agents" / "wio" / "config.toml").exists()


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_init_help_and_describe_document_skills_and_flags(wio: Wio) -> None:
    """AC-6: `--help` and `wio describe init` document new flags and behavior."""
    # Given no repository or config is required

    # When `wio init --help` and `wio describe init` run (text and `--json`)
    help_run = wio.run(["init", "--help"])
    text_desc = wio.run(["describe", "init"])
    json_desc = wio.run(["describe", "init", "--json"])

    # Then `--no-skills`, `--skills-symlink-claude`, and symlink rules are documented
    assert help_run.exit_code == 0
    assert "--no-skills" in help_run.stdout
    assert "--skills-symlink-claude" in help_run.stdout
    assert text_desc.exit_code == 0
    assert "--no-skills" in text_desc.stdout
    assert "--skills-symlink-claude" in text_desc.stdout
    assert "claude-code" in text_desc.stdout
    assert json_desc.exit_code == 0
    payload = json.loads(json_desc.stdout)
    assert payload["name"] == "init"
    assert any("--no-skills" in form["usage"] for form in payload["forms"])
    assert any("--skills-symlink-claude" in form["usage"] for form in payload["forms"])
    assert any("claude-code" in inv for inv in payload["invariants"])
