---
name: wio-analyse
description: >-
  Analyze past `wio` sessions (`wio log`, git history, and harness transcripts)
  to measure turn, token, time, and friction hotspots and propose
  evidence-backed workflow improvements without modifying repository files. Use
  standalone for retrospectives or as an input to `wio-workflow-tune`.
---

# Analyzing past `wio` sessions

Use this skill to inspect how a project's `wio` workflow actually performed in
recent sessions and produce concrete, evidence-backed proposals for improving
config, rules, templates, skills, or hooks.

**Read-only boundary:** `wio-analyse` never modifies repository files. Hand
accepted proposals to `wio-workflow-tune` (or the driver) to apply.

## Session orientation

Before asking questions or parsing logs, print a short overview of how this
analysis works so the driver knows what will be inspected and can ask about the
workflow along the way (keep it brief, or shorten it for returning drivers):

1. **Select scope:** identify the Work(s), git range, or session transcript(s)
   to inspect, plus an optional baseline run to compare against.
2. **Collect telemetry:** read `wio log`, git `Wio-*` history, live
   `.agents/wio/` config/rules/templates, and harness transcripts when
   available.
3. **Measure & diagnose:** break down turns, tokens, wall/active time, and
   friction events by stage and session, then pinpoint root causes.
4. **Propose improvements:** deliver a ranked list of workflow, rule, config,
   or hook changes ready for `wio-workflow-tune`.

## 1. Select scope and collect evidence

If not already specified by the driver, ask briefly which Work id(s), recent
PR/branch, or session transcript(s) to analyze (and whether to compare against
a prior baseline).

Gather whatever evidence sources exist (gracefully skipping unavailable ones):

1. **`wio` clone event log:** run `wio log show [<work>] --json` and, when
   deeper session lineage, bundle sizes, or rule citations are needed, inspect
   the per-clone JSONL log under `$WIO_HOME/log/` (`~/.agents/wio/log/` by
   default).
2. **Git trailer history:** inspect commits carrying `Wio-*` trailers
   (`git log --stat`) for the target Work(s) to see diff size, commit counts,
   stage retries, gate verdicts (`pass` / `fail` / `unknown`), and empty
   commits.
3. **Harness transcripts (when available):** inspect referenced session
   transcripts (for example, Antigravity `transcript.jsonl`, Claude Code JSONL
   logs, or Codex session logs) using compact parsing or targeted queries
   rather than dumping raw transcripts into context.
4. **Live workflow surface:** read `.agents/wio/config.toml`, templates,
   rulesets, skills, and repository hooks so every finding maps to real files
   and settings.

## 2. Measure stage and session metrics

Compute the metrics supported by the available data, grouped by stage/session
and summarized across the run:

- **Delivery shape:** touched files, added/removed lines, commit count, stage
  count, and gate retry/failure counts.
- **Turns & context growth:** turns per session/stage, peak context size (to
  spot quadratic context inflation), and uncached input, cache-read, and output
  tokens (noting when output tokens dominate blended cost).
- **Time breakdown:** active time vs. wall-clock time (excluding human waits),
  time per stage, and the slowest check, test, or commit commands.
- **Friction indicators:**
  - async polling turns (instead of passive wakeup),
  - `wio context` or shell `stdout` overflows and truncations,
  - guessed-path read errors and stale-edit failures (e.g., silent auto-format
    drift),
  - CLI syntax errors (`wio trailers --items` / `--cite`, `--help` lookups),
  - sandbox/permission retries and redundant check/test runs,
  - first-try commit pass rate and irrelevant/unselected rule citations.

## 3. Diagnose workflow bottlenecks

Map the largest measured hotspots to root causes across these categories:

- **Pipeline weight:** heavy multi-stage presets running on small or
  declarative changes that fit a lighter template or preset.
- **Session & context hygiene:** long single sessions where `session = "fresh"`
  or subagent boundaries would cap context, missing touched-file handoffs
  between stages, or unbounded `git diff` / verbose test output overflowing
  tool caps.
- **Verification & hook overhead:** full lint/test suites repeated right before
  commit hooks re-run them, double-stage hooks, serial slow suites, or slow
  post-edit hooks.
- **Rule & root scoping:** stages inheriting irrelevant rulesets through wide
  `roots` or missing `rules_exclude`, overly verbose rules, or missing
  stage-specific verification guidance.
- **Model & effort tiering:** heavyweight models running bounded mechanical
  reviews or doc-only stages where lighter `next_metadata` tiers perform just
  as well.
- **Contract-definition drift:** mid-delivery `amend` churn or false
  assumptions pointing back to weak current-state grounding or missing
  invariants in `wio-define`.

## 4. Report ranked improvement proposals

Present a concise, actionable report:

1. **Scorecard & hotspots:** a compact summary table (comparing against a
   baseline when provided) followed by the top 3–5 stage or cost hotspots.
2. **Ranked proposals:** order by expected impact-to-effort ratio. For each
   proposal, state:
   - **Evidence:** exact stage, metric, failure count, or log/transcript
     signal.
   - **Target layer:** `config.toml` (stage, preset, root, override,
     `size_threshold`), rule (`wio rules`), template, skill, or repo hook.
   - **Expected impact & trade-off:** estimated turns/tokens/time/reliability
     gain and any quality or coverage risk.
   - **Recommended route:** direct tuning via `wio-workflow-tune`, bounded
     benchmark spike (e.g., model tiering), or formal `wio-define` Work.
3. **Next step:** offer to pass the driver's chosen proposals directly into
   `wio-workflow-tune` to apply and verify them.
