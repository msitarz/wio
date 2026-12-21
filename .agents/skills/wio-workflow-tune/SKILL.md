---
name: wio-workflow-tune
description: >-
  Guide evolving and tuning a repository's `wio` workflow (config, actions,
  stages, gates, templates, rules, roots, harness overrides, and hooks) via
  progressive intent discovery, live grounding, optional `wio-analyse` session
  telemetry, and `wio check` verification. Use when changing or optimizing a
  project's `wio` workflow.
---

# Tuning and evolving a `wio` workflow

Use this skill to change or optimize a repository's live `wio` workflow safely
through progressive intent discovery: align on how the workflow runs today,
optionally ground improvements in past-session evidence via `wio-analyse`,
check blast radius on active Works, apply minimal edits, and verify everything
mechanically.

## Session orientation

Before asking questions, print a short overview of how this session will run so
the driver knows what each step does and can ask about `wio` or the project's
workflow at any time (keep it brief, or shorten it for returning drivers when
harness memory shows they already know the flow):

1. **Ground truth:** inspect live `.agents/wio/` config, templates, rules,
   active Works, and `wio describe`, then align on how the workflow currently
   runs.
2. **Optional session analysis (`wio-analyse`):** inspect `wio log` and past
   session transcripts when tuning from real usage metrics or friction.
3. **Discover intent & blast radius:** refine proposed workflow changes in
   small batches, checking effects on active Works, rule reachability, and
   hooks.
4. **Apply & verify:** edit workflow files against `wio describe`, refresh
   `wio.lock`, and run `wio check` plus repository checks.
5. **Sync downstream artifacts:** update workflow docs and offer to re-run
   `wio-define-meta` if templates, roots, hierarchy, or `define` stages
   changed.

## 1. Ground live workflow state and driver familiarity

Inspect the live workflow before asking the driver anything—never guess `wio`
config keys or semantics:

1. **Read current workflow:** inspect `.agents/wio/config.toml` (or run
   `wio config show`), `wio templates list`, `wio rules list`,
   `wio contracts list`, and `wio next`.
2. **Check companion files:** note whether `.agents/wio/wio.lock`, workflow
   docs (`AGENTS.md`, `docs/workflow.md`), skills (`wio-define`,
   `wio-deliver`), and repo hooks (commit or post-edit hooks) exist.
3. **Consult `wio describe`:** run `wio describe <topic>` (`config`,
   `templates`, `rules`, `contracts`, `lock`, `next`, `trailers`) for each area
   the change touches so edits match the installed `wio` version's exact schema
   and invariants.
4. **Check driver familiarity & align:** consult harness user/project memory if
   available, or ask briefly whether the driver is familiar with the current
   workflow setup:
   - If **unfamiliar**, give a clear overview of the current actions, stages,
     gates, templates, roots, and rule presets before proposing changes.
   - If **familiar**, share a terse 3–5 bullet *"Current workflow & active
     state"* summary (explicitly flagging any active Works in flight) so both
     sides confirm ground truth.

## 2. Optional evidence pass with `wio-analyse`

- When the driver wants to reduce token/turn/time cost, fix recurring friction,
  or learn from recent runs, follow the `wio-analyse` skill
  (`.agents/skills/wio-analyse/SKILL.md` when present) as a read-only pass
  first, then confirm which ranked proposals to apply in this session.
- When the driver already brings a specific workflow goal (such as adding a
  gate, template, root, or rule), continue directly to Step 3.

## 3. Conduct progressive intent discovery and blast-radius checks

Interview the driver in small batches (2–4 questions at a time) to settle:

- **Problem & desired outcome:** what failure mode, bottleneck, or missing
  guarantee motivates the change?
- **Right layer for the fix:**
  - Prefer deterministic linters, tests, or git/post-edit hooks over prose
    rules when a constraint can be checked mechanically.
  - Prefer harness-agnostic `wio` rules, stage scoping (`roots`,
    `rules_include`, `rules_exclude`), and templates over harness-specific
    prompts.
  - Keep harness-specific dispatch or thresholds isolated in
    `[stages.<name>.harnesses.<harness>]` or
    `[bundle.harnesses.<harness>]`.
- **Blast radius & invariants:**
  - **Active Works:** check whether renaming/removing stages, presets, roots,
    or templates will break active contracts (`wio contracts list`) or
    invalidate in-flight `wio next` progress.
  - **Retired dependencies:** check whether removing a template or altering
    action pipelines affects retired `depends_on` validation in
    `wio contracts check`.
  - **Rule reachability & bundle size:** verify every selected rule is reached
    by the stage's `roots` (or `root_independent = true`, never both) and keep
    new rules and stage goals concise so `wio context` bundles stay lean.
  - **Change route:** confirm whether to apply the edits directly (small
    `Wio-Work: none` branch/PR) or route a large workflow redesign through
    `wio-define` as a tracked Work contract.

Recap the agreed changes, touched files, and migration risks before editing.

## 4. Apply edits and verify mechanically

1. Apply minimal, coherent edits to `.agents/wio/config.toml`, templates, rules
   (`wio rules new` or matching the ruleset's `CODE-slug.md` convention),
   skills, and repo hooks.
2. If the repository tracks `.agents/wio/wio.lock`, run `wio lock` to refresh
   recorded hashes.
3. Run `wio check` and fix every error; review any warnings or notes with the
   driver.
4. Spot-check runtime behavior: run `wio next` (and `wio context <work>
   <action> <stage>` when an active Work exists) to verify rendered stage
   guidance, selected rules, and bundle size.
5. Run the repository's own lint and test checks on all modified files.

## 5. Sync downstream skills and documentation

1. **Check `wio-define` sync:** if `[works] hierarchy`, templates,
   `[roots.*]`, or `define` / `review-contract` stages changed, flag that the
   project's `wio-define` skill may now be stale and offer to run
   `wio-define-meta` to regenerate it.
2. **Update workflow docs:** reconcile affected statements in local workflow
   docs (such as `docs/workflow.md` or `AGENTS.md`), linking to config,
   templates, or skills instead of copying them and stating current intent
   rather than verification runs.
3. **Commit & PR handoff:** follow the repository's commit, trailer
   (`wio trailers none` when outside a Work), and PR rules.
