# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the shared `wio.formats.delivery` policy (Work 8wg0g9)."""

from wio.formats.delivery import (
    DEFAULT_SIZE_THRESHOLD,
    DeliveryThresholds,
    ExplicitFileTarget,
    InlineTarget,
    TempFileTarget,
    resolve_active_harness,
    resolve_delivery_target,
    resolve_delivery_thresholds,
    spill_note,
)
from wio.models.config import DEFAULT_HARNESSES, Bundle, BundleHarness
from wio.models.frozen import freeze


def test_no_harness_session_uses_global_threshold_and_default_fallback() -> None:
    """AC-2: absent harness sessions keep `harness_detected=False`."""
    # Given no harness session variables and both unset and explicit global limits
    env: dict[str, str] = {}

    # When thresholds resolve for default and configured bundle settings
    default = resolve_delivery_thresholds(Bundle(), DEFAULT_HARNESSES, (), env.get)
    configured = resolve_delivery_thresholds(
        Bundle(size_threshold=2048), DEFAULT_HARNESSES, (), env.get
    )

    # Then harness_detected is False and auto_threshold falls back to 4096 when unset
    assert default == DeliveryThresholds(
        harness_detected=False,
        auto_threshold=DEFAULT_SIZE_THRESHOLD,
        explicit_threshold=None,
    )
    assert configured == DeliveryThresholds(
        harness_detected=False, auto_threshold=2048, explicit_threshold=2048
    )


def test_single_harness_uses_per_harness_override_or_global_fallback() -> None:
    """AC-2: one matched harness prefers its override, then global, then 4096."""
    # Given an active antigravity session (including empty string presence semantics)
    env = {"ANTIGRAVITY_CONVERSATION_ID": ""}
    overridden = Bundle(
        size_threshold=2048,
        harnesses=freeze({"antigravity": BundleHarness(size_threshold=8192)}),
    )
    zero_override = Bundle(
        size_threshold=2048,
        harnesses=freeze({"antigravity": BundleHarness(size_threshold=0)}),
    )
    omitted = Bundle(
        size_threshold=2048,
        harnesses=freeze({"antigravity": BundleHarness()}),
    )

    # When thresholds resolve for overridden, zero, omitted, and unconfigured bundles
    with_override = resolve_delivery_thresholds(
        overridden, DEFAULT_HARNESSES, (), env.get
    )
    with_zero = resolve_delivery_thresholds(
        zero_override, DEFAULT_HARNESSES, (), env.get
    )
    with_omitted = resolve_delivery_thresholds(omitted, DEFAULT_HARNESSES, (), env.get)
    unconfigured = resolve_delivery_thresholds(Bundle(), DEFAULT_HARNESSES, (), env.get)

    # Then explicit and auto thresholds follow per-harness -> global -> 4096 precedence
    assert with_override == DeliveryThresholds(
        harness_detected=True, auto_threshold=8192, explicit_threshold=8192
    )
    assert with_zero == DeliveryThresholds(
        harness_detected=True, auto_threshold=0, explicit_threshold=0
    )
    assert with_omitted == DeliveryThresholds(
        harness_detected=True, auto_threshold=2048, explicit_threshold=2048
    )
    assert unconfigured == DeliveryThresholds(
        harness_detected=True,
        auto_threshold=DEFAULT_SIZE_THRESHOLD,
        explicit_threshold=None,
    )


def test_preference_resolves_multi_harness_with_env_over_config() -> None:
    """AC-2: `WIO_PREFER_HARNESS` overrides `prefer_harness` cleanly."""
    # Given two active harnesses with distinct overrides and config preference
    bundle = Bundle(
        harnesses=freeze(
            {
                "antigravity": BundleHarness(size_threshold=8192),
                "codex": BundleHarness(size_threshold=1024),
            }
        )
    )
    prefer = ("antigravity", "codex")
    base_env = {"ANTIGRAVITY_CONVERSATION_ID": "a1", "CODEX_THREAD_ID": "c1"}

    # When resolved with config preference, env override, "none", unknown, and blank
    by_config = resolve_delivery_thresholds(
        bundle, DEFAULT_HARNESSES, prefer, base_env.get
    )
    by_env = resolve_delivery_thresholds(
        bundle,
        DEFAULT_HARNESSES,
        prefer,
        {**base_env, "WIO_PREFER_HARNESS": "codex"}.get,
    )
    cleared = resolve_delivery_thresholds(
        bundle,
        DEFAULT_HARNESSES,
        prefer,
        {**base_env, "WIO_PREFER_HARNESS": "none"}.get,
    )
    unknown_env = resolve_delivery_thresholds(
        bundle,
        DEFAULT_HARNESSES,
        prefer,
        {**base_env, "WIO_PREFER_HARNESS": "unknown_tool"}.get,
    )
    blank_env = resolve_delivery_thresholds(
        bundle, DEFAULT_HARNESSES, prefer, {**base_env, "WIO_PREFER_HARNESS": " , "}.get
    )

    # Then env beats config, "none"/unknown drop to ambiguous min, blank keeps config
    assert by_config == DeliveryThresholds(
        harness_detected=True, auto_threshold=8192, explicit_threshold=8192
    )
    assert by_env == DeliveryThresholds(
        harness_detected=True, auto_threshold=1024, explicit_threshold=1024
    )
    assert cleared == DeliveryThresholds(
        harness_detected=True, auto_threshold=1024, explicit_threshold=1024
    )
    assert unknown_env == DeliveryThresholds(
        harness_detected=True, auto_threshold=1024, explicit_threshold=1024
    )
    assert blank_env == DeliveryThresholds(
        harness_detected=True, auto_threshold=8192, explicit_threshold=8192
    )


def test_ambiguous_multi_harness_uses_minimum_thresholds() -> None:
    """AC-2: ambiguous matches take minimums across matched harnesses."""
    # Given two active harnesses with no resolving preference
    env = {"ANTIGRAVITY_CONVERSATION_ID": "a1", "CLAUDE_CODE_SESSION_ID": "c1"}
    partial = Bundle(
        harnesses=freeze({"antigravity": BundleHarness(size_threshold=8192)})
    )

    # When thresholds resolve for partial overrides and fully unconfigured bundles
    mixed = resolve_delivery_thresholds(partial, DEFAULT_HARNESSES, (), env.get)
    unset = resolve_delivery_thresholds(Bundle(), DEFAULT_HARNESSES, (), env.get)

    # Then auto_threshold uses min(configured or 4096) and explicit_threshold omits None
    assert mixed == DeliveryThresholds(
        harness_detected=True,
        auto_threshold=DEFAULT_SIZE_THRESHOLD,
        explicit_threshold=8192,
    )
    assert unset == DeliveryThresholds(
        harness_detected=True,
        auto_threshold=DEFAULT_SIZE_THRESHOLD,
        explicit_threshold=None,
    )


def test_resolve_delivery_target_handles_flags_and_auto_threshold() -> None:
    """AC-3, AC-4: flags override auto-delivery; harness uses `>` auto_threshold."""
    # Given harness and human thresholds at 4096 bytes
    harness = DeliveryThresholds(
        harness_detected=True, auto_threshold=4096, explicit_threshold=None
    )
    human = DeliveryThresholds(
        harness_detected=False, auto_threshold=4096, explicit_threshold=None
    )

    # When targets resolve across explicit flags and boundary sizes
    targets = (
        resolve_delivery_target(
            output=False, inline=False, output_bytes=5000, thresholds=human
        ),
        resolve_delivery_target(
            output=False, inline=False, output_bytes=4096, thresholds=harness
        ),
        resolve_delivery_target(
            output=False, inline=False, output_bytes=4097, thresholds=harness
        ),
        resolve_delivery_target(
            output=False, inline=True, output_bytes=9999, thresholds=harness
        ),
        resolve_delivery_target(
            output=None, inline=False, output_bytes=10, thresholds=human
        ),
        resolve_delivery_target(
            output=None, inline=False, output_bytes=9999, thresholds=harness
        ),
        resolve_delivery_target(
            output="out.md", inline=False, output_bytes=10, thresholds=human
        ),
    )

    # Then each case maps to its exact DeliveryTarget variant
    assert targets == (
        InlineTarget(),
        InlineTarget(),
        TempFileTarget(auto=True),
        InlineTarget(),
        TempFileTarget(auto=False),
        TempFileTarget(auto=False),
        ExplicitFileTarget("out.md"),
    )
    assert TempFileTarget() == TempFileTarget(auto=False)
    assert TempFileTarget().auto is False


def test_spill_note_formats_exact_single_line_notice() -> None:
    """`spill_note` formats the shared `note:` line ending in a newline."""
    # Given a UTF-8 byte count and destination path
    # When spill_note formats the notice
    line = spill_note(4097, "/tmp/wio/describe/config-abc.txt")

    # Then it returns the exact one-line note ending in a newline
    assert line == (
        "note: wrote 4097 bytes to /tmp/wio/describe/config-abc.txt "
        "(pass --inline for stdout).\n"
    )


def test_resolve_stage_settings_returns_stage_defaults_and_normalizes_empty() -> None:
    """AC-3 wiring: `resolve_stage_settings` returns defaults and clears `""`."""
    # Given stages with non-empty and empty-string next_metadata
    from wio.formats.delivery import ResolvedStage, resolve_stage_settings
    from wio.models.config import Stage

    defaulted = Stage(goal="Review.", session="fresh", next_metadata="model=flash")
    cleared = Stage(goal="Review.", session="any", next_metadata="")

    # When stage settings resolve without harness matches
    resolved_default = resolve_stage_settings(defaulted, DEFAULT_HARNESSES, (), {}.get)
    resolved_cleared = resolve_stage_settings(cleared, DEFAULT_HARNESSES, (), {}.get)

    # Then stage defaults pass through and empty string normalizes to None
    assert resolved_default == ResolvedStage(
        session="fresh", next_metadata="model=flash"
    )
    assert resolved_cleared == ResolvedStage(session="any", next_metadata=None)


def test_resolve_stage_settings_single_harness_override() -> None:
    """AC-3: single matched harness overrides stage session and metadata."""
    # Given a stage with defaults and a codex override in a codex session
    from wio.formats.delivery import ResolvedStage, resolve_stage_settings
    from wio.models.config import Stage, StageHarness

    stage = Stage(
        goal="Review.",
        session="any",
        next_metadata="default hint",
        harnesses=freeze(
            {"codex": StageHarness(session="fresh", next_metadata="luna")}
        ),
    )
    env = {"CODEX_THREAD_ID": "t1"}

    # When stage settings resolve
    resolved = resolve_stage_settings(stage, DEFAULT_HARNESSES, (), env.get)

    # Then codex overrides both session and next_metadata
    assert resolved == ResolvedStage(session="fresh", next_metadata="luna")


def test_resolve_stage_settings_partial_override_and_empty_clear() -> None:
    """AC-3: partial override inherits unset fields and `""` clears metadata."""
    # Given a stage with defaults and a claude-code override clearing next_metadata
    from wio.formats.delivery import ResolvedStage, resolve_stage_settings
    from wio.models.config import Stage, StageHarness

    stage = Stage(
        goal="Review.",
        session="fresh",
        next_metadata="default hint",
        harnesses=freeze({"claude-code": StageHarness(next_metadata="")}),
    )
    env = {"CLAUDE_CODE_SESSION_ID": "c1"}

    # When stage settings resolve
    resolved = resolve_stage_settings(stage, DEFAULT_HARNESSES, (), env.get)

    # Then session falls back to stage default and empty string clears next_metadata
    assert resolved == ResolvedStage(session="fresh", next_metadata=None)


def test_resolve_stage_settings_unmatched_ambiguous_and_preferred_harness() -> None:
    """AC-3: unmatched/ambiguous falls back; preference selects one harness."""
    # Given stage overrides for claude-code and antigravity under various env configs
    from wio.formats.delivery import ResolvedStage, resolve_stage_settings
    from wio.models.config import Stage, StageHarness

    stage = Stage(
        goal="Review.",
        session="any",
        next_metadata="default hint",
        harnesses=freeze(
            {
                "claude-code": StageHarness(session="fresh", next_metadata="opus"),
                "antigravity": StageHarness(next_metadata="flash"),
            }
        ),
    )
    both = {"CLAUDE_CODE_SESSION_ID": "c1", "ANTIGRAVITY_CONVERSATION_ID": "a1"}
    prefer = ("claude-code",)

    # When resolved across unmatched, config-preferred, unknown/none, and env-preferred
    unmatched = resolve_stage_settings(stage, DEFAULT_HARNESSES, prefer, {}.get)
    unconfigured = resolve_stage_settings(
        stage, DEFAULT_HARNESSES, prefer, {"CODEX_THREAD_ID": "t1"}.get
    )
    log_preferred = resolve_stage_settings(stage, DEFAULT_HARNESSES, prefer, both.get)
    unknown_pref = resolve_stage_settings(
        stage, DEFAULT_HARNESSES, prefer, {**both, "WIO_PREFER_HARNESS": "unknown"}.get
    )
    cleared = resolve_stage_settings(
        stage, DEFAULT_HARNESSES, prefer, {**both, "WIO_PREFER_HARNESS": "none"}.get
    )
    preferred = resolve_stage_settings(
        stage,
        DEFAULT_HARNESSES,
        prefer,
        {**both, "WIO_PREFER_HARNESS": "antigravity"}.get,
    )

    # Then unmatched/ambiguous fall back to defaults and preferences select properly
    assert unmatched == ResolvedStage(session="any", next_metadata="default hint")
    assert unconfigured == ResolvedStage(session="any", next_metadata="default hint")
    assert log_preferred == ResolvedStage(session="fresh", next_metadata="opus")
    assert unknown_pref == ResolvedStage(session="any", next_metadata="default hint")
    assert cleared == ResolvedStage(session="any", next_metadata="default hint")
    assert preferred == ResolvedStage(session="any", next_metadata="flash")


def test_resolve_active_harness_handles_sole_preferred_and_ambiguous() -> None:
    """AC-3: `resolve_active_harness` returns sole/preferred match or `None`."""
    # Given built-in harnesses with various single, nested, empty, and preferred envs
    nested = {
        "CLAUDE_CODE_SESSION_ID": "c1",
        "ANTIGRAVITY_CONVERSATION_ID": "a1",
    }

    # When `resolve_active_harness` runs
    unmatched = resolve_active_harness(DEFAULT_HARNESSES, (), {}.get)
    sole_empty_value = resolve_active_harness(
        DEFAULT_HARNESSES, (), {"CLAUDE_CODE_SESSION_ID": ""}.get
    )
    sole_claude = resolve_active_harness(
        DEFAULT_HARNESSES, (), {"CLAUDE_CODE_SESSION_ID": "c1"}.get
    )
    ambiguous = resolve_active_harness(DEFAULT_HARNESSES, (), nested.get)
    prefer_claude = resolve_active_harness(
        DEFAULT_HARNESSES, (), {**nested, "WIO_PREFER_HARNESS": "claude-code"}.get
    )
    prefer_ag = resolve_active_harness(
        DEFAULT_HARNESSES, (), {**nested, "WIO_PREFER_HARNESS": "antigravity"}.get
    )
    prefer_none = resolve_active_harness(
        DEFAULT_HARNESSES, (), {**nested, "WIO_PREFER_HARNESS": "none"}.get
    )
    log_prefer = resolve_active_harness(DEFAULT_HARNESSES, ("claude-code",), nested.get)

    # Then sole or preferred matches are returned and unmatched/ambiguous return None
    assert unmatched is None
    assert sole_empty_value == "claude-code"
    assert sole_claude == "claude-code"
    assert ambiguous is None
    assert prefer_claude == "claude-code"
    assert prefer_ag == "antigravity"
    assert prefer_none is None
    assert log_prefer == "claude-code"


def test_custom_top_level_harness_drives_stage_and_threshold_resolution() -> None:
    """AC-4: custom top-level harnesses drive thresholds and stage overrides."""
    # Given a custom harness, prefer_harness, bundle threshold, and stage override
    from wio.formats import delivery
    from wio.formats.delivery import ResolvedStage, resolve_stage_settings
    from wio.models.config import Harness, Stage, StageHarness

    harnesses = freeze(
        {**DEFAULT_HARNESSES, "custom": Harness(session=("CUSTOM_SID",))}
    )
    prefer = ("custom", "codex")
    bundle = Bundle(harnesses=freeze({"custom": BundleHarness(size_threshold=100)}))
    stage = Stage(
        goal="Review.",
        session="any",
        next_metadata="default-meta",
        harnesses=freeze(
            {"custom": StageHarness(session="fresh", next_metadata="custom-meta")}
        ),
    )
    env = {"CUSTOM_SID": "u1", "CODEX_THREAD_ID": "t1"}

    # When active harness, thresholds, and stage settings resolve
    active = resolve_active_harness(harnesses, prefer, env.get)
    thresholds = resolve_delivery_thresholds(bundle, harnesses, prefer, env.get)
    resolved = resolve_stage_settings(stage, harnesses, prefer, env.get)

    # Then custom overrides win and `wio.formats.delivery` has no `Log` dependency
    assert active == "custom"
    assert thresholds == DeliveryThresholds(
        harness_detected=True,
        auto_threshold=100,
        explicit_threshold=100,
    )
    assert resolved == ResolvedStage(session="fresh", next_metadata="custom-meta")
    assert "Log" not in vars(delivery)
