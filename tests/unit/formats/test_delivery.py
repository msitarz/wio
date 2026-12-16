# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the shared `wio.formats.delivery` policy (Work 8wg0g9)."""

from wio.formats.delivery import (
    DEFAULT_SIZE_THRESHOLD,
    DeliveryThresholds,
    ExplicitFileTarget,
    InlineTarget,
    TempFileTarget,
    resolve_delivery_target,
    resolve_delivery_thresholds,
)
from wio.models.config import Bundle, BundleHarness, Log
from wio.models.frozen import freeze


def test_no_harness_session_uses_global_threshold_and_default_fallback() -> None:
    """AC-2: absent harness sessions keep `harness_detected=False`."""
    # Given no harness session variables and both unset and explicit global limits
    log = Log()
    env: dict[str, str] = {}

    # When thresholds resolve for default and configured bundle settings
    default = resolve_delivery_thresholds(Bundle(), log, env.get)
    configured = resolve_delivery_thresholds(Bundle(size_threshold=2048), log, env.get)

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
    log = Log()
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
    with_override = resolve_delivery_thresholds(overridden, log, env.get)
    with_zero = resolve_delivery_thresholds(zero_override, log, env.get)
    with_omitted = resolve_delivery_thresholds(omitted, log, env.get)
    unconfigured = resolve_delivery_thresholds(Bundle(), log, env.get)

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
    """AC-2: `WIO_PREFER_HARNESS` overrides `log.prefer_harness` cleanly."""
    # Given two active harnesses with distinct overrides and config preference
    bundle = Bundle(
        harnesses=freeze(
            {
                "antigravity": BundleHarness(size_threshold=8192),
                "codex": BundleHarness(size_threshold=1024),
            }
        )
    )
    log = Log(prefer_harness=("antigravity", "codex"))
    base_env = {"ANTIGRAVITY_CONVERSATION_ID": "a1", "CODEX_THREAD_ID": "c1"}

    # When resolved with config preference, env override, "none", unknown, and blank
    by_config = resolve_delivery_thresholds(bundle, log, base_env.get)
    by_env = resolve_delivery_thresholds(
        bundle, log, {**base_env, "WIO_PREFER_HARNESS": "codex"}.get
    )
    cleared = resolve_delivery_thresholds(
        bundle, log, {**base_env, "WIO_PREFER_HARNESS": "none"}.get
    )
    unknown_env = resolve_delivery_thresholds(
        bundle, log, {**base_env, "WIO_PREFER_HARNESS": "unknown_tool"}.get
    )
    blank_env = resolve_delivery_thresholds(
        bundle, log, {**base_env, "WIO_PREFER_HARNESS": " , "}.get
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
    log = Log()
    env = {"ANTIGRAVITY_CONVERSATION_ID": "a1", "CLAUDE_CODE_SESSION_ID": "c1"}
    partial = Bundle(
        harnesses=freeze({"antigravity": BundleHarness(size_threshold=8192)})
    )

    # When thresholds resolve for partial overrides and fully unconfigured bundles
    mixed = resolve_delivery_thresholds(partial, log, env.get)
    unset = resolve_delivery_thresholds(Bundle(), log, env.get)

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
            output="out.md", inline=False, output_bytes=10, thresholds=human
        ),
    )

    # Then each case maps to its exact DeliveryTarget variant
    assert targets == (
        InlineTarget(),
        InlineTarget(),
        TempFileTarget(),
        InlineTarget(),
        TempFileTarget(),
        ExplicitFileTarget("out.md"),
    )
