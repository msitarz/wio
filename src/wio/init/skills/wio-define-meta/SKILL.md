---
name: wio-define-meta
description: >-
  Generate or regenerate a project-specific `wio-define` skill tailored to a
  repository's maturity stage, `wio` configuration, templates, and hierarchy
  mode. Use when setting up contract definition for a `wio` project or when a
  project graduates to a new maturity stage.
---

# Generating a project's `wio-define` skill

Use this skill to author or update a repository's `wio-define` skill so it
matches the project's current maturity stage and live `wio` configuration
without carrying unused stages or mismatched workflow instructions.

## Session orientation

Before asking questions, print a short overview of how this skill works so the
driver knows what each step does and can ask about `wio` or the workflow along
the way (keep it to a few bullets, or shorten it for drivers who already know
the flow):

1. **Inspect config & repo:** read `.agents/wio/config.toml`, available
   templates, rules, and repository structure to infer the project's maturity
   stage.
2. **Confirm stage & milestone:** agree on Stage 1 (Genesis), Stage 2
   (Scaffolded), or Stage 3 (Evolution), plus the concrete milestone that will
   trigger regenerating `wio-define` next (for Stages 1 and 2).
3. **Confirm local conventions:** clarify Work vs. small-change boundaries,
   worktree/PR habits, and review lifecycle scope.
4. **Generate & verify:** write `wio-define/SKILL.md`, wire
   `[stages.define] skill = "wio-define"` if desired, refresh `wio.lock` when
   present, and run `wio check`.

## 1. Inspect the repository and `wio` configuration

Read the project's live setup before asking the driver anything:

1. Inspect `.agents/wio/config.toml` (or run `wio config show`) and
   `wio templates list` (plus `wio templates show <name>` for each template).
2. Record the project's actual settings:
   - `[works] hierarchy` (`nesting` vs. `flat`),
   - templates, kinds (`[templates.kinds]`), shapes (`leaf`, `parent`), and
     bound `[actions]`,
   - declared `[roots.*]` and rule presets,
   - `define`, `amend`, and `ratify` actions/stages (including review gates,
     `completion_ref`, prolog/epilog, and any harness `next_metadata`),
   - `[skills] paths` (if configured) and whether `.agents/wio/wio.lock`
     exists.
3. Scan repository docs (`AGENTS.md`, `README.md`, workflow docs) and top-level
   code structure to infer the project's maturity stage.

## 2. Confirm maturity stage and graduation milestone

Present the inferred stage with brief evidence from the repository and let the
driver confirm or override:

1. **Stage 1 — Genesis (architecture and NFRs undefined)**
   - **Discovery focus:** problem framing, runtime/deployment model, NFRs
     (latency, security, durability, operability), system boundaries, and open
     technical unknowns.
   - **Contract shape:** framing root/parent contract (under `nesting`) plus
     small architecture or spike contracts; mark implementation details as
     provisional or deferred until spikes land.
   - **Graduation milestone:** ask the driver to name the concrete milestone
     that moves the project to Stage 2 (for example, core architecture, initial
     scaffold, and primary boundaries landed).
2. **Stage 2 — Scaffolded (architecture and initial infra known)**
   - **Discovery focus:** integration seams, ownership across existing
     modules/services, schema/API/boundary contracts, and deterministic checks
     that gate delivery.
   - **Contract shape:** feature contracts wired to existing interfaces, with
     explicit non-goals.
   - **Graduation milestone:** ask the driver to name the concrete milestone
     that moves the project to Stage 3 (for example, MVP running end-to-end and
     core logic now evolving under compatibility constraints).
3. **Stage 3 — Evolution (MVP or existing logic being extended)**
   - **Discovery focus:** behavioral deltas, preserved invariants, backwards
     compatibility, migration/rollback safety, and targeted regression or
     evaluation cases. Include a brief escape hatch to widen discovery when a
     Work introduces a greenfield subsystem with undefined architecture or NFRs.
   - **Contract shape:** narrow contracts with falsifiable acceptance criteria
     and clear blast-radius limits.
   - **Graduation milestone:** none required; note that `wio-define-meta` can
     still be re-run whenever templates, hierarchy mode, or workflow stages
     change.

## 3. Confirm project-specific conventions

Ask only what the config and docs do not already specify (in one short batch):

- **Skill location:** `.agents/skills/wio-define/SKILL.md` (auto-discovered by
  harnesses before a Work exists as well as from `wio context`) vs. a custom
  directory in `[skills] paths` (only loaded when `wio context` names it).
- **Contract boundary:** when a change warrants a Work contract vs. a small
  `Wio-Work: none` commit.
- **Lifecycle scope:** whether `wio-define` covers the full single-session loop
  (drafting/defining → fresh contract review → human confirmation → contract
  PR) or stops after committing `define`.
- **Worktree and PR habits:** any branch/worktree convention if not already set
  in action prologs/epilogs.

## 4. Write the tailored `wio-define/SKILL.md`

Generate a concise, concrete `wio-define/SKILL.md` tailored to **only the
confirmed stage and live config** (do not bloat it with inactive stages or
invented templates). Include these sections:

1. **Opening orientation:** instruct the agent to open by printing a short
   numbered overview of how `wio-define` works and inviting questions about the
   project's workflow (compact or skippable for returning drivers).
2. **Stage transition check (Stages 1 and 2 only):** state the driver's
   graduation milestone near the top so the agent flags when the project has
   crossed it and prompts re-running `wio-define-meta` to regenerate
   `wio-define` for the next stage.
3. **Entry points and route check:** handle both starting from scratch
   (quick draft capture vs. immediate definition) and continuing an existing
   Work via `wio context <work> define define`, plus the small-change
   (`Wio-Work: none`) check.
4. **Current-state grounding and driver familiarity:** inspect the relevant
   code and docs first; check driver familiarity (using harness user/project
   memory when available, or asking briefly); give a walkthrough of how the
   part works and fits in the system if unfamiliar, or a terse 3–5 bullet
   current-state alignment check if familiar so both sides verify ground truth.
5. **Outcome-based splitting and template selection:**
   - Map each of the project's real templates and roots to clear selection
     criteria.
   - Split broad requests into smaller, independently deliverable outcomes to
     keep review burden low and agent execution reliable.
   - **If `[works] hierarchy = "nesting"`:** include parent/child nesting
     instructions (drafting the parent/child tree cheaply first, multi-level
     nesting when needed, defining top-to-bottom so parents establish shared
     glossary/constraints/system criteria before children, and extracting
     shared boundaries into a sibling leaf linked via `depends_on`).
   - **If `[works] hierarchy = "flat"`:** omit parent/child nesting entirely
     and instruct flat outcome splitting ordered with `depends_on`.
6. **Progressive intent discovery (stage-tailored):** tailor interview prompts
   to the confirmed stage's focus; ask in small batches; turn guesses into
   explicit decisions or tracked assumptions; recap alignment before writing;
   clarify that revising an unlanded contract on the contract branch re-runs
   `define` + review, while revising an already-landed contract uses `amend`
   (when configured).
7. **Authoring, rules, and review granularity:** rely on the rules delivered by
   `wio context` rather than copying rule text; validate with
   `wio contracts check`; commit with exact `wio trailers` output. If covering
   the full `define` lifecycle, describe fresh review dispatch (single
   contract, small-tree/parent-anchored group in one fresh review session, or
   parallel reviews only when they cannot race on git commits in the same
   worktree), human confirmation, and PR handoff.

## 5. Wire config, lockfile, and verify

1. If `[stages.define]` in `.agents/wio/config.toml` currently uses `goal`,
   offer to switch it to `skill = "wio-define"` (removing `goal`, because
   non-human stages require exactly one of `goal` or `skill`).
2. If the project tracks `.agents/wio/wio.lock`, run `wio lock` to record the
   new skill hash and config hash.
3. Run `wio check` (or `wio config check` and `wio lock check`) and fix any
   diagnostics before handing back to the driver.
