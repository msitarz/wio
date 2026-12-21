---
name: wio-guide
description: >-
  Answer questions about a repository's live `wio` workflow (actions, stages,
  gates, templates, rules, roots, active Works, and available skills) in
  read-only mode by inspecting `.agents/wio/` and `wio describe`. Use when
  onboarding to a project or asking how its `wio` workflow works without
  starting definition, delivery, or workflow edits.
---

# Exploring a project's `wio` workflow

Use this skill to onboard contributors and answer questions about how this
repository's `wio` workflow operates, grounded strictly in the live
configuration and installed `wio` CLI.

**Read-only boundary:** `wio-guide` never edits repository files, creates
Works, or records trailers. When a contributor decides to act, hand off to the
appropriate skill or command instead of mutating state here.

## Opening orientation

- For **broad onboarding questions** (such as *"how does this project's
  workflow work?"*), start with a short overview of what you can explain
  (the action/stage pipeline, templates and roots, rules for specific paths,
  active Works via `wio next`, and `wio` CLI semantics), then present a
  high-level workflow map and invite follow-up questions.
- For **targeted questions**, skip the menu and answer directly.

## 1. Ground every answer in the live repository

Never guess config keys, template names, stage names, or rules—inspect only the
sources needed to answer the question accurately:

- **Pipeline, actions, stages, gates, and hierarchy:** read
  `.agents/wio/config.toml` (or run `wio config show`) plus local workflow docs
  when present (`AGENTS.md`, `docs/workflow.md`, `GLOSSARY.md`).
- **Templates and contract shapes:** run `wio templates list` (and
  `wio templates show <name>` when comparing specific templates).
- **Rules and path applicability:** run `wio rules list` or
  `wio rules list --path <file>` (and `wio rules show <ruleset.CODE>` for full
  rule rationale).
- **Active Works and readiness:** run `wio contracts list` and `wio next` to
  explain what is currently in flight or blocked (for example, `after`,
  `depends_on`, or `completion_ref`).
- **Engine concepts and CLI syntax:** run `wio describe [<command>]` (or
  `wio describe --example`) so explanations match the installed `wio` version.
- **Installed workflow skills:** check `.agents/skills/`, `.claude/skills/`,
  and any `[skills] paths` declared in `.agents/wio/config.toml` so
  contributors discover what skills exist in this repo.

## 2. Explain clearly at the contributor's level

- **High-level first for onboarding:** summarize the lifecycle in plain
  language (actions in order, hierarchy mode, key templates, review/human
  gates, and how to start a session with `wio next` and `wio context`) before
  drilling into details—avoid dumping raw config files.
- **Direct and concrete for targeted questions:** name exact templates, stage
  names, roots, rules, commands, and relative file paths from the live
  repository.
- **Include the "why":** when config comments, rules, or local docs explain why
  a gate, root, or convention exists, share that brief rationale so the
  workflow makes sense rather than feeling arbitrary.
- **Respect familiarity:** consult harness user/project memory if available so
  returning contributors receive concise answers without repeated basics.

## 3. Hand off cleanly when shifting to action

Stay strictly read-only. If the contributor asks to move from Q&A into doing
work, point to (or confirm switching to) the matching workflow path:

- **Draft, split, or define a Work:** `wio-define` (or `wio-define-meta` to
  generate/regenerate `wio-define` for the project's maturity stage).
- **Deliver a ready Work:** `wio-deliver` (or `wio next` + `wio context`
  stage-by-stage).
- **Diagnose past session telemetry:** `wio-analyse`.
- **Change or optimize the workflow:** `wio-workflow-tune`.
