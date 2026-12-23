# SPDX-License-Identifier: Apache-2.0
"""Acceptance scenarios for the event-log settings of a config."""

import json
from typing import TYPE_CHECKING

import pytest

from tests.acceptance.channels import Channel

if TYPE_CHECKING:
    from tests.acceptance.dsl.wio import Wio

CONFIG = ".agents/wio/config.toml"


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_built_in_harnesses_need_no_configuration(wio: Wio) -> None:
    """AC-1: The config exposes the built-in harnesses with default sources."""
    # Given a config that omits the log settings.
    wio.fixture("config/rich")
    wio.put(CONFIG, b"")

    # When the default settings are shown and the config is checked.
    shown_harnesses = wio.run(["config", "show", "harnesses"])
    shown_prefer = wio.run(["config", "show", "prefer_harness"])
    shown_log = wio.run(["config", "show", "log"])
    checked = wio.run(["config", "check"])

    # Then all built-in settings show their defaults and the config passes.
    assert shown_harnesses.exit_code == shown_prefer.exit_code == 0
    assert shown_log.exit_code == checked.exit_code == 0
    assert shown_harnesses.lines == [
        "harnesses.antigravity.parent = []  # default",
        (
            'harnesses.antigravity.root = ["ANTIGRAVITY_ROOT_CONVERSATION_ID"]'
            "  # default"
        ),
        ('harnesses.antigravity.session = ["ANTIGRAVITY_CONVERSATION_ID"]  # default'),
        "harnesses.claude-code.parent = []  # default",
        "harnesses.claude-code.root = []  # default",
        'harnesses.claude-code.session = ["CLAUDE_CODE_SESSION_ID"]  # default',
        'harnesses.codex.parent = ["CODEX_SESSION_ID"]  # default',
        "harnesses.codex.root = []  # default",
        (
            'harnesses.codex.session = ["CODEX_THREAD_ID", "CODEX_SESSION_ID"]'
            "  # default"
        ),
    ]
    assert shown_prefer.lines[0] == "prefer_harness = []  # default"
    assert shown_log.lines == ['log.record_env_vars = ["AI_AGENT"]  # default']


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_configured_harnesses_add_or_replace_entries(wio: Wio) -> None:
    """AC-2: A configured harness replaces a built-in harness as a whole."""
    # Given a config that adds cursor with session ["CURSOR_TRACE_ID"] and
    # parent ["CURSOR_PARENT_ID"], and replaces codex with ["MY_CODEX_ID"].
    wio.fixture("config/rich")
    wio.put(
        CONFIG,
        b'[harnesses.cursor]\nsession = ["CURSOR_TRACE_ID"]\n'
        b'parent = ["CURSOR_PARENT_ID"]\n[harnesses.codex]\n'
        b'session = ["MY_CODEX_ID"]\n',
    )

    # When the settings are listed and shown.
    listed = wio.run(["config", "list"])
    shown = wio.run(["config", "show", "harnesses"])

    # Then list includes antigravity, cursor, codex and claude-code. Show reports
    # the two cursor lists with source file, an empty codex parent list, and
    # the built-in defaults for antigravity and claude-code.
    assert listed.exit_code == shown.exit_code == 0
    assert all(
        f"harnesses.{name}.session" in listed.stdout
        for name in ("antigravity", "cursor", "codex", "claude-code")
    )
    assert shown.lines == [
        "harnesses.antigravity.parent = []  # default",
        (
            'harnesses.antigravity.root = ["ANTIGRAVITY_ROOT_CONVERSATION_ID"]'
            "  # default"
        ),
        ('harnesses.antigravity.session = ["ANTIGRAVITY_CONVERSATION_ID"]  # default'),
        "harnesses.claude-code.parent = []  # default",
        "harnesses.claude-code.root = []  # default",
        'harnesses.claude-code.session = ["CLAUDE_CODE_SESSION_ID"]  # default',
        "harnesses.codex.parent = []  # default",
        "harnesses.codex.root = []  # default",
        'harnesses.codex.session = ["MY_CODEX_ID"]  # file',
        'harnesses.cursor.parent = ["CURSOR_PARENT_ID"]  # file',
        "harnesses.cursor.root = []  # default",
        'harnesses.cursor.session = ["CURSOR_TRACE_ID"]  # file',
    ]


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_harness_preference_keeps_order(wio: Wio) -> None:
    """AC-3: A preference names known harnesses in order."""
    # Given a preference for Codex over Claude Code.
    wio.fixture("config/rich")
    wio.put(CONFIG, b'prefer_harness = ["codex", "claude-code"]\n')

    # When the preference is shown and the config is checked.
    shown = wio.run(["config", "show", "prefer_harness"])
    checked = wio.run(["config", "check"])

    # Then the preference is from the file and the config passes.
    assert shown.exit_code == checked.exit_code == 0
    assert shown.lines[0] == 'prefer_harness = ["codex", "claude-code"]  # file'


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize("value", ['["MY_VAR"]', "[]"])
def test_additional_environment_variables_replace_the_default(
    wio: Wio, value: str
) -> None:
    """AC-4: A project can select extra variables or select none."""
    # Given configs that set record_env_vars to ["MY_VAR"] and [].
    wio.fixture("config/rich")
    wio.put(CONFIG, f"[log]\nrecord_env_vars = {value}\n".encode())

    # When each list is shown and its config is checked.
    shown = wio.run(["config", "show", "log.record_env_vars"])
    checked = wio.run(["config", "check"])

    # Then show reports ["MY_VAR"] and [] with source file, and both checks
    # exit 0.
    assert shown.lines[0] == f"log.record_env_vars = {value}  # file"
    assert shown.exit_code == checked.exit_code == 0


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    ("text", "path"),
    [
        ('prefer_harness = ["cursor"]', "prefer_harness"),
        ('prefer_harness = ["codex", "codex"]', "prefer_harness"),
        ('[harnesses.none]\nsession = ["X"]', "harnesses.none"),
        ('[harnesses."bad name"]\nsession = ["X"]', 'harnesses."bad name"'),
        ("[harnesses.a]", "harnesses.a.session"),
        ("[harnesses.a]\nsession = []", "harnesses.a.session"),
        ('[harnesses.a]\nsession = ["bad name"]', "harnesses.a.session"),
        ('[harnesses.a]\nsession = ["S", "S"]', "harnesses.a.session"),
        (
            '[harnesses.a]\nsession = ["S"]\nparent = ["1X"]',
            "harnesses.a.parent",
        ),
        (
            '[harnesses.a]\nsession = ["S"]\nparent = ["X", "X"]',
            "harnesses.a.parent",
        ),
        (
            '[harnesses.a]\nsession = ["S"]\nroot = ["1X"]',
            "harnesses.a.root",
        ),
        (
            '[harnesses.a]\nsession = ["S"]\nroot = ["X", "X"]',
            "harnesses.a.root",
        ),
        ('[log]\nrecord_env_vars = ["bad name"]', "log.record_env_vars"),
        ('[log]\nrecord_env_vars = ["AI_AGENT", "AI_AGENT"]', "log.record_env_vars"),
        ("[log]\nbogus = 1", "log.bogus"),
        ('[harnesses.a]\nsession = ["S"]\nbogus = 1', "harnesses.a.bogus"),
    ],
)
def test_invalid_log_settings_name_the_affected_key(
    wio: Wio, text: str, path: str
) -> None:
    """AC-3, AC-5: One invalid setting gives one error at its key path."""
    # Given a config with one faulty log setting.
    wio.fixture("config/rich")
    wio.put(CONFIG, text.encode())

    # When the config is checked.
    checked = wio.run(["config", "check"])

    # Then it exits 1 and reports one error at the affected key, with the describe
    # footer only when the error is an unknown key.
    assert checked.exit_code == 1
    if "unknown key" in checked.lines[0]:
        assert len(checked.lines) == 2
        assert checked.lines[1] == (
            "Run `wio describe config` for valid settings and keys."
        )
    else:
        assert len(checked.lines) == 1
    assert checked.lines[0].startswith(f"error: {path}: ")


@pytest.mark.channels(Channel.CLI)
def test_other_commands_refuse_invalid_log_settings(wio: Wio) -> None:
    """AC-5: The config check reports bad settings and other commands refuse them."""
    # Given a config with an unknown key under log.
    wio.fixture("config/rich")
    wio.put(CONFIG, b"[log]\nbogus = 1")
    checked = wio.run(["config", "check"])

    # When another command needs the config.
    refused = wio.run(["contracts", "check"])

    # Then it exits 2, repeats the config error on stderr (without footer) and
    # leaves stdout empty.
    assert refused.exit_code == 2
    assert refused.stdout == ""
    assert refused.stderr.splitlines() == checked.lines[:-1]


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
@pytest.mark.parametrize(
    ("text", "where", "key"),
    [
        (
            '[log.harnesses.custom]\nsession = ["CUSTOM_SID"]\n',
            "log.harnesses",
            "harnesses",
        ),
        ('[log]\nprefer_harness = ["codex"]\n', "log.prefer_harness", "prefer_harness"),
    ],
    ids=["log-harnesses", "log-prefer-harness"],
)
def test_removed_log_harness_keys_are_rejected_as_unknown(
    wio: Wio, text: str, where: str, key: str
) -> None:
    """AC-2: `[log.harnesses]` and `[log] prefer_harness` fail `wio config check`."""
    # Given a config with a removed harness key under [log].
    wio.fixture("config/rich")
    wio.put(CONFIG, text.encode())

    # When `wio config check` runs in text and JSON modes.
    checked = wio.run(["config", "check"])
    checked_json = wio.run(["config", "check", "--json"])

    # Then both exit 1 with one unknown-key error naming the top level of the config.
    assert checked.exit_code == 1
    assert checked_json.exit_code == 1
    assert len(checked.lines) == 2
    assert checked.lines[0].startswith(
        f"error: {where}: unknown key `{key}` in `[log]`."
    )
    assert "the top level of the config" in checked.lines[0]
    assert checked.lines[1] == (
        "Run `wio describe config` for valid settings and keys."
    )
    (diag,) = json.loads(checked_json.stdout)
    assert diag["severity"] == "error"
    assert diag["where"] == where
    assert f"unknown key `{key}` in `[log]`" in diag["message"]
    assert "the top level of the config" in diag["message"]


@pytest.mark.channels(Channel.IN_PROCESS, Channel.CLI)
def test_custom_harness_and_ghost_overrides_validate_against_top_level(
    wio: Wio,
) -> None:
    """AC-3: bundle and stage overrides accept `custom` and reject `ghost`."""
    # Given top-level [harnesses.custom] and both custom and ghost overrides.
    wio.fixture("config/rich")
    wio.put(
        CONFIG,
        wio.read(CONFIG)
        + (
            b'\n[harnesses.custom]\nsession = ["CUSTOM_SID"]\n'
            b"[bundle.harnesses.custom]\nsize_threshold = 200\n"
            b"[bundle.harnesses.ghost]\nsize_threshold = 200\n"
            b"[stages.define.harnesses.custom]\n"
            b'next_metadata = "ok"\n'
            b"[stages.define.harnesses.ghost]\n"
            b'next_metadata = "bad"\n'
        ),
    )

    # When `wio config check --json` runs.
    checked = wio.run(["config", "check", "--json"])

    # Then `custom` is accepted while `ghost` errors at both override tables.
    assert checked.exit_code == 1
    found = json.loads(checked.stdout)
    assert [(d["where"], "ghost" in d["message"]) for d in found] == [
        ("bundle.harnesses", True),
        ("stages.define.harnesses", True),
    ]
    assert all("custom" not in d["message"] for d in found)
