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
TOML string, including a multiline string. Both fields are discoverable through
the config commands, and `wio config check` rejects values of other types.
Existing configs can omit both keys.

### **AC-2** Ready stages show their action's prolog

The ready stage in `wio next` and `wio next <work>` shows its action's prolog
before the `wio context` command. The prolog is available on the first stage and
on later stages, including fresh-session stages and stages proposed again
after a failed gate.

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

### **AC-5** Guidance preserves stage and record semantics

Changing a prolog or epilog leaves stage selection, gate results, action
readiness, and `Wio-*` records unchanged. Repeating `wio next` against the
same inputs produces the same advice without writing state.

### **AC-6** wio's workflow uses action guidance

The repository's `define` and `deliver` prologs direct agents to create or
reuse a dedicated worktree under `.claude/worktrees/`. Their epilogs direct
agents to open or update the appropriate PR.

### **AC-7** Delivery shows the PR handoff before retirement

Both delivery pipelines keep the contracts selected for retirement until the
commit that completes delivery, so `wio next` can preview the PR handoff
before they are removed.

- When the human `confirm` gate is required, the `docs-review` pass leaves the
  contracts available for `confirm`, and the `confirm` pass commit retires
  them.
- When `WIO_AUTO` bypasses `confirm` under the existing gate rules, the
  `docs-review` pass commit retires them.
- A failed review or a human confirmation still required by the gate rules
  leaves retirement pending.

The configured stage guidance and `docs/workflow.md` describe the same
retirement boundary.
