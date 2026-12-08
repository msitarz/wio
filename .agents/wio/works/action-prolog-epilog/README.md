<!-- wio
id = "j1nq1c"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Action prolog and epilog in wio next

## Purpose

Agents need action-specific setup and handoff instructions where they decide
what to do next, so they use the intended worktree and hand off completed work.

## Goals

- Projects can configure instructions that apply at the beginning and end of an
  action.
- Drivers and agents can see those instructions when `wio next` advises them.

## Non-Goals

- Requiring a merge before a subsequent action can start.
- Enforcing checkout policy or executing instructions, git operations, or PR
  operations.

## Assumptions

- A-1. An agent joining an action midway may still need the setup instructions.
- A-2. Projects can write epilogs safe to repeat because `wio next` has no
  record of whether the driver followed one.

## Visuals

On baseline `5c137a9`, `wio next` proposes a ready stage with a `wio context`
command and generic follow-up advice, or reports the Work's state.

With action guidance, a ready stage also carries its action's prolog, and a
completed action can surface its epilog alongside the Work's current status.

The successful delivery paths below show where the retirement instruction and
the configured pipeline diverge today, and where the proposed epilog preview
fits before retirement.

```mermaid
flowchart TD
    subgraph baseline["Baseline at 5c137a9"]
        B["docs-review pass"]
        B --> BR["Stage guidance retires contracts"]
        B --> BC["Both delivery presets still list confirm next"]
    end
    subgraph proposed["Proposed successful delivery"]
        P{"Is confirm required?"}
        P -->|Yes| D["Record docs-review pass and keep contracts"]
        D --> CP["Preview epilog at confirm"]
        CP --> CR["Record confirm pass and retire contracts"]
        P -->|WIO_AUTO bypasses confirm| DP["Preview epilog at docs-review"]
        DP --> DR["Record docs-review pass and retire contracts"]
        CR --> PR["Open or update the delivery PR"]
        DR --> PR
    end
```

## Acceptance criteria

### **AC-1** Actions accept optional guidance

`[actions.<name>].prolog` and `[actions.<name>].epilog` each accept an optional
TOML string, including a multiline string.

#### Configured instructions are discoverable

- **Given** `actions.define.prolog` has a two-line setup instruction and
  `actions.define.epilog` has a single-line PR instruction.
- **When** `wio config check`, `wio config list --json`, and
  `wio config show actions.define --json` run.
- **Then** the check passes and both listings expose the two configured
  strings at their key paths, including the prolog's line break.

#### Guidance values must be strings

- **Given** either guidance key is set to a TOML array of strings.
- **When** `wio config check` runs.
- **Then** it exits with an error that identifies the offending key.

#### An action can omit guidance

- **Given** an otherwise valid config with neither key set for `define`.
- **When** `wio config check` runs.
- **Then** it passes without requiring guidance.

### **AC-2** Ready stages show their action's prolog

The ready stage in `wio next` and `wio next <work>` shows its action's prolog
before the `wio context` command.

#### Starting an action

- **Given** `define` has a prolog and its first stage is ready.
- **When** `wio next` and `wio next <work>` run.
- **Then** both show the configured prolog before the `wio context` command
  for that stage.

#### Entering a fresh session midway through an action

- **Given** `define` has a prolog, its first stage is recorded, and its next
  stage is a fresh-session review gate.
- **When** either form of `wio next` runs.
- **Then** it proposes the review gate with the fresh-session indicator and
  shows the same action prolog before the command.

#### Returning to an earlier stage after failure

- **Given** the review gate for `define` has a `fail` record and `define` has
  a prolog.
- **When** either form of `wio next` runs.
- **Then** it proposes redoing the preceding stage with the same prolog.

### **AC-3** Action completion surfaces the epilog

Both forms of `wio next` identify the action and show its epilog when the
driver can act on it or needs to see it before the final commit.

#### Completed handoff

For an active Work, consider the action named by its latest effective,
non-stale record for a stage in a current pipeline, using the existing record
order. Both forms show that action's epilog as available when its latest run
is complete under the existing stage and gate rules. A record for a different
action supersedes the earlier handoff when it becomes the latest such record.
A failed, reverted, or invalidated run ceases to qualify once the existing
rules no longer count it as complete. A run with zero records supplies no
completed handoff.

`wio next <work>` shows the available handoff with the Work's existing `ready`,
`blocked`, or `done` status. `wio next` lists all ready Works and also includes
blocked or done Works with an available handoff. A Work whose contract has
been removed is omitted from the aggregate output and still produces the
unknown-Work error when requested by id.

#### Preview before completion

Both forms show an epilog preview with a ready stage when recording that stage
successfully would complete its action. This includes the stage before a final
human gate when `WIO_AUTO` bypasses the gate. When a preview and an available
handoff both apply, both forms show them together. The preview tells the
driver to act after successful completion.

#### A completion handoff and a successor preview coexist

- **Given** `define` has completed with an epilog, and `deliver` has an epilog
  and a single ready stage with no records yet.
- **When** either form of `wio next` runs.
- **Then** it shows the `define` epilog as available and the `deliver` epilog
  as a preview alongside the proposed `deliver` stage.

#### A dependency blocks the next action

- **Given** `define` has completed with an epilog, and `deliver` is blocked
  by an unfinished dependency.
- **When** `wio next` and `wio next <work>` run.
- **Then** both include the blocked Work and show the `define` epilog as
  available.

#### The last action finishes on an active Work

- **Given** `deliver` is the last action, its latest run is complete with an
  epilog, and the contract still exists.
- **When** `wio next` and `wio next <work>` run.
- **Then** both show the Work as done with the `deliver` epilog available.

#### The successor starts

- **Given** `define` completed with an epilog and a later effective record
  marks the first stage of a still-incomplete `deliver` run.
- **When** either form of `wio next` runs.
- **Then** the `define` handoff is absent.

#### Reverting a pass reopens the gate

- **Given** `define` has an epilog, its required final gate's only pass record
  completed the action, and that commit is reverted.
- **When** either form of `wio next` runs.
- **Then** it proposes the gate again and shows the `define` epilog as a
  preview.

### **AC-4** JSON callers receive the same guidance

Both forms of `wio next --json` add the following optional guidance keys to
each Work object.

- `prolog` is the proposed ready action's configured instruction as a string.
- `epilogs` is an array of one or two objects, each with `action` (the action
  name as a string), `instruction` (the configured instruction as a string),
  and `available` (`true` for a completed handoff and `false` for a preview).
  When both entries apply, the available handoff comes first.

Each key is omitted when its guidance is absent. An available handoff is
included even if the successor has no guidance configured. Existing fields
retain their names, values, and types. When no guidance applies to a Work, its
text and JSON output match the existing format.

#### A ready stage carries two epilogs in order

- **Given** `define` has completed with the epilog `Open the contract PR.`
  and `deliver` has a single ready stage with `Use a worktree.` as its prolog
  and `Open the delivery PR.` as its epilog.
- **When** `wio next --json` and `wio next <work> --json` run.
- **Then** the Work object in each response includes these guidance fields.

```json
{
  "prolog": "Use a worktree.",
  "epilogs": [
    {
      "action": "define",
      "instruction": "Open the contract PR.",
      "available": true
    },
    {
      "action": "deliver",
      "instruction": "Open the delivery PR.",
      "available": false
    }
  ]
}
```

#### The next action has no guidance

- **Given** a completed `define` with an epilog and a ready, unstarted
  `deliver` with neither guidance key configured.
- **When** either JSON form runs.
- **Then** the object omits `prolog` and `epilogs` contains exactly one
  available entry for `define`.

#### No guidance applies to the Work

- **Given** a ready Work whose actions have no guidance configured.
- **When** either text or JSON form runs.
- **Then** its output matches the existing format, including the absence of
  both guidance keys in JSON.

### **AC-5** Guidance preserves stage and record semantics

Changing a prolog or epilog leaves stage selection, gate results, action
readiness, and `Wio-*` records unchanged. Repeating `wio next` against the
same inputs produces the same advice without writing state.

#### Editing guidance changes advice only

- **Given** an action at its ready final gate with both guidance keys set,
  and a snapshot of its next step and `Wio-*` records.
- **When** either guidance string is replaced with distinct text and
  `wio next <work>` runs twice.
- **Then** both runs show the replacement text and give identical output.
  The stage, readiness, gate metadata, and `Wio-*` records match the snapshot,
  and neither run writes to the working tree, git history, or event log.

### **AC-6** wio's workflow uses action guidance

The repository's own `define` and `deliver` actions carry worktree setup and
PR handoff guidance.

#### The repository exposes its own action instructions

- **Given** the repository's workflow config.
- **When** `wio config show actions.define` and
  `wio config show actions.deliver` run.
- **Then** each action's `prolog` directs the agent to create or reuse a
  dedicated worktree under `.claude/worktrees/`. The `define` epilog says to
  open or update the contract PR, and the `deliver` epilog says to open or
  update the delivery PR.

### **AC-7** Delivery shows the PR handoff before retirement

Both delivery pipelines keep the contracts selected for retirement until the
commit that completes delivery, so `wio next` can preview the PR handoff
before they are removed.

The configured stage guidance and `docs/workflow.md` describe the same
retirement boundary.

#### Human confirmation is required

- **Given** either delivery pipeline has passed `docs-review`, and `confirm`
  is required and awaiting a result.
- **When** the driver follows the configured delivery guidance and records a
  `confirm` pass, with `wio next` run on each side of the commit.
- **Then** the contracts are present at `confirm`, and the first call
  previews the PR handoff. The `confirm` commit removes the contracts, and
  the second call omits the retired Work. A targeted call for the retired Work
  reports an unknown Work.

#### Automatic mode bypasses confirmation

- **Given** `docs-review` is ready in either delivery pipeline and `WIO_AUTO`
  bypasses the final `confirm` gate under the existing gate rules.
- **When** `wio next` is run and the reviewer follows the configured delivery
  guidance to record a `docs-review` pass.
- **Then** the output at `docs-review` previews the PR handoff, and the pass
  commit retires the selected contracts without a `confirm` record.

#### Documentation review fails

- **Given** `docs-review` is ready and the selected contracts are present.
- **When** the reviewer records `fail`, even with `WIO_AUTO` enabled.
- **Then** the contracts remain present, and `wio next` proposes
  `promote-docs` again and omits both the delivery epilog preview and the
  available delivery handoff.
