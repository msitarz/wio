---
name: wio-define
description: >-
  Guide defining wio Work contracts in this repository: grounding current
  state, splitting and nesting outcomes, choosing templates, conducting
  progressive intent discovery, running fresh contract reviews, and confirming
  contracts. Use when drafting, defining, or splitting a Work, or when
  `wio context` directs you to this skill for the `define` stage.
---

# Defining `wio` Work contracts

This repository is in **Stage 3 (Evolution)** and uses
`works.hierarchy = "nesting"` in [config.toml](../../wio/config.toml), which
declares the live actions, stages, roots, and presets. Run contract definition
interactively in a single session with the driver, handing off only fresh
contract reviews to subagents.

## Session orientation

Before asking the driver questions, print a short overview of how this session
will run so every step is clear and new contributors know they can ask about
`wio` or the project's workflow at any time (keep it brief, or skip it when
harness memory shows the driver already knows this flow and has not asked):

1. **Ground truth:** confirm this needs a Work contract, inspect the affected
   code/docs, and align on how the system works today.
2. **Shape & split:** decide quick draft vs. full definition, split broad
   requests into nested outcomes if needed, and pick templates and roots.
3. **Discover intent:** align on behavioral deltas, invariants, boundaries, and
   assumptions in short question batches (updating earlier unlanded contracts
   if intent shifts).
4. **Author & validate:** reshape contracts with `wio contracts skeleton`,
   apply the rules from `wio context`, verify with `wio contracts check`, and
   commit `define` with `wio trailers`.
5. **Review & confirm:** run fresh `review-contract` (per contract or grouped
   by parent), confirm with the driver, and open or update the contract PR.

## 1. Check the route, entry point, and worktree

1. **Route check:** small changes with no design decisions take the
   `Wio-Work: none` path in [AGENTS.md](../../../AGENTS.md), which documents
   repository commit and PR rules. Proceed with a Work contract when behavior,
   interfaces, workflow config, or non-trivial invariants need alignment.
2. **Entry point:**
   - **Quick draft capture (deferring full definition):** run
     `uv run --no-sync wio contracts new feature --title "<title>"`, capture a
     one-sentence `Purpose` and rough `Intent` notes, run
     `uv run --no-sync wio contracts check`, and stop.
   - **Starting a new Work to define now:** create the draft first (or after
     grounding/splitting below) so `wio context <work> define define` can load
     the contract rules.
   - **Continuing an existing draft or `define` stage:** run
     `uv run --no-sync wio context <work> define define` (reading the printed
     file path if delivered to a file) so the active `contracts.authoring` and
     `writing.all` rules are in context. Never copy those rules into the skill
     or rely on memory of them.
3. **Worktree:** before editing contracts for an active definition, create or
   reuse `.claude/worktrees/<work>` per `[actions.define]` in
   [config.toml](../../wio/config.toml), and run `UV_OFFLINE=1 make install`
   once if `.venv` is absent.

## 2. Align on current state and driver familiarity

Requesting a change requires both the agent and the driver to share an accurate
model of how the affected part works and fits into the system:

1. **Inspect first:** read the relevant source modules, `README.md`,
   `GLOSSARY.md`, tests, and affected sections of
   [concepts.md](../../../docs/concepts.md) (which holds the engine concepts
   and invariants) before questioning the driver.
2. **Check driver familiarity:** consult harness user/project memory if
   available; otherwise ask briefly whether the driver is already up to speed
   on how the affected area currently works.
3. **Confirm shared ground truth:**
   - If the driver is **unfamiliar** with the area, give a clear walkthrough of
     what the part does, its boundaries, and how it fits in the system before
     discussing changes.
   - If the driver is **familiar**, skip teaching basics, but still share a
     terse 3–5 bullet *"Current state & seams"* check so both sides verify they
     hold the same ground truth and catch drift or misreads early.
   - When harness memory is available, note which areas the driver already
     knows well so later sessions stay concise.

## 3. Split, nest by outcome, and pick templates

1. **Split by independently deliverable outcomes** (never by technical layers)
   whenever a request holds several outcomes. Smaller, outcome-scoped contracts
   keep review burden manageable and produce more reliable agent delivery. Use
   multi-level nesting when a broad capability naturally decomposes further.
2. **Draft the tree cheaply first:** when splitting, create the parent with
   `uv run --no-sync wio contracts new feature --title "<title>"` and seed its
   children with `uv run --no-sync wio contracts new feature --parent <id>
   --title "<title>"` in `feature.draft` (`Purpose` + brief `Intent` seeds).
   Review the tree shape with the driver before writing full criteria.
3. **Nesting rules:**
   - Define **top-to-bottom**: define the parent first so shared `Glossary`,
     `Constraints` (`<!-- wio: inherit -->`), and system-level criteria settle
     before its children.
   - Extract shared boundaries or primitives needed by sibling leaves into a
     dedicated leaf child and connect siblings with `depends_on` (never prose
     links).
4. **Choose the final template and roots** (see
   [workflow.md](../../../docs/workflow.md) for pipeline details and
   [templates](../../wio/templates) for each template's shape):
   - `feature.parent` (`integrate`, `roots = ["@descendants"]`): integrates
     child Works and holds shared constraints/glossary plus system-level
     criteria.
   - `feature.leaf` (`typed-boundary`): introduces new module boundaries or
     `.pyi` stubs.
   - `direct` (`direct`): small, declarative, or single-boundary change with no
     new module boundaries or `.pyi` stubs, that still updates `wio describe`
     or docs (`README.md` / `GLOSSARY.md` / `docs/`).
   - `minimal` (`minimal`): small internal change or bug fix affecting neither
     `wio describe` nor docs.
   - Set leaf `roots` to the touched roots (`["wio"]`, `["repo"]`, or
     `["wio", "repo"]`).

## 4. Conduct progressive intent discovery

Interview the driver in small, high-leverage batches (2–4 questions at a time)
focused on Stage 3 concerns:

- **Behavioral deltas:** exact new or changed observable guarantees and CLI /
  API shapes.
- **Preserved invariants & compatibility:** existing behavior, formats, exit
  codes, or component boundaries that must remain unchanged.
- **Failure, refusal, and rollback boundaries:** edge cases, error handling,
  migration safety, blast-radius limits, and explicit non-goals.
- **Assumptions:** surface every unconfirmed guess so the driver either decides
  it now or accepts it as a numbered assumption (`A-1`, ...).
- **Greenfield escape hatch:** if the Work introduces a brand-new subsystem
  with undefined architecture or NFRs, widen discovery first to problem
  framing, runtime/NFR trade-offs, system boundaries, and small spike children
  before locking implementation criteria.

Recap alignment (current state, intended outcome, template/split, key non-goals
and assumptions) before rewriting the contract.

### When intent shifts during tree definition

Progressive discovery often changes an earlier decision while defining a child
or dependent Work:

- **Unlanded contract (still on the contract branch, not yet on
  `origin/main`):** edit the affected parent or sibling, commit a new `define`
  record (`uv run --no-sync wio trailers <id> define define`), and re-run
  `review-contract`. Do **not** use `amend` before the contract has landed.
- **Already-landed contract (on `origin/main` or in delivery):** switch to the
  `amend` action (`amend` → `review-amendment` → `confirm`) so delivery
  invalidation and change tracking apply.

## 5. Reshape, validate, and commit `define`

1. Ensure `uv run --no-sync wio context <work> define define` has been read for
   the contract being authored so every rule in `--- rules ---` is satisfied.
2. Rewrite a draft into its target template using
   `uv run --no-sync wio contracts skeleton <template> --work <id>`. Keep the
   Work's `id` and `depends_on`, drop the draft's `roots` and `[actions]` so
   the target template's defaults apply, set the leaf's real `roots`, and
   remove the `Intent` section.
3. Validate with `uv run --no-sync wio contracts check` (or
   `uv run --no-sync wio check`) and check formatting/spelling (`rumdl check`,
   `typos`).
4. Commit each defined contract with exact
   `uv run --no-sync wio trailers <work> define define` output (never hand-type
   `Wio-*` lines).

## 6. Fresh `review-contract`, `confirm`, and PR handoff

Every defined contract must pass `review-contract` (`gate = true`,
`session = "fresh"`). Under `verification.VER005`, the fresh reviewer commits
its own `--allow-empty` verdict directly, so **never run concurrent
`review-contract` subagents that commit to the same git worktree at the same
time**.

Pick the review granularity that best fits the work:

- **Single contract** (or large standalone leaf): launch one fresh subagent
  immediately after committing `define`.
- **Small tree (e.g., parent + 2 children) or parent-anchored group:** finish
  defining the group top-to-bottom so parent/child boundaries settle, then
  launch **one fresh subagent for that group** to run
  `wio context <id> define review-contract` on each contract, cross-check
  parent/child coherence (`ACC005`, `ACC006`, `CON010`, `CST001`), and commit
  one `wio trailers` verdict per contract in order.
- **Parallel reviews across independent contracts or groups:** only run
  reviewers concurrently when they cannot race on git commits in the same
  worktree (otherwise run fresh review subagents sequentially or group them).

Pass each reviewer the contract id(s), relevant commit SHA(s), and remind it to
run `uv run --no-sync wio context <id> define review-contract`, skip re-reading
rules already in `--- rules ---`, record and commit its verdict per
`verification.VER005`, and return the verdict, commit SHA, and any findings.

Handling review outcomes:

- **`fail`:** address findings in this session (asking the driver when intent
  is ambiguous), commit a fresh `define` record, and re-run `review-contract`.
  Stop and ask the driver if the same contract fails twice.
- **`unknown`:** stop and resolve the ambiguity with the driver.
- **`pass`:** once all contracts in scope pass `review-contract`, summarize the
  defined contract(s) and ask the driver to confirm (`confirm` human gate).
  After approval, record each `confirm` pass with exact
  `uv run --no-sync wio trailers <id> define confirm --result pass --judge
  human` output in an `--allow-empty` commit, run `uv run --no-sync wio next`,
  and open or update the contract PR (`[actions.define]` requires landing on
  `origin/main` before `deliver` unblocks).
