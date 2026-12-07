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
completed action can surface its epilog alongside the next stage or the Work's
done state.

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

`wio next` identifies the action and shows its epilog after the action's
pipeline completes under the existing record and gate rules. The handoff can
appear alongside a subsequent stage before the subsequent action starts, or
alongside the done state for a terminal action whose contract is still active.
When `wio next` proposes the last stage needed for completion, it also previews
the epilog as follow-up guidance to carry out after successful completion.
This applies when `WIO_AUTO` bypasses the final human gate as well. A failed
gate leaves the epilog unavailable.

### **AC-4** JSON callers receive the same guidance

Both forms of `wio next --json` expose the applicable guidance as structured
data. The prolog is a string. Epilog data identifies the action by name and
provides the instruction as a string and its availability as a boolean so
callers can distinguish a preview from a completed action's handoff. For
actions without guidance, the existing text and JSON output is preserved.

### **AC-5** Guidance preserves stage and record semantics

Changing a prolog or epilog leaves stage selection, gate results, action
readiness, and `Wio-*` records unchanged. Repeating `wio next` against the
same inputs produces the same advice without writing state.

### **AC-6** wio's workflow uses action guidance

The repository's `define` and `deliver` prologs direct agents to create or
reuse a dedicated worktree under `.claude/worktrees/`. Their epilogs direct
agents to open or update the appropriate PR. Delivery guidance places approved
contract retirement in the final recorded delivery commit, so the agent sees
the PR handoff even if that commit removes the contract.
