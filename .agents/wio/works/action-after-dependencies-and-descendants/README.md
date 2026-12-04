<!-- wio
id = "vetcqw"
template = "feature.leaf"
roots = ["wio"]
depends_on = []
-->

# Action-scoped dependencies in after (@dependencies and @descendants)

## Purpose

`wio next` currently treats `depends_on` as blocking every action of a Work
(including `define`) and hardcodes `"deliver"` for parent-child blocking, so
allowing `@dependencies:<action>` and `@descendants:<action>` in
`[actions.<name>].after` lets each action declare its own cross-Work
prerequisites without hardcoding action names.

## Goals

- Config validation accepts `@dependencies:<action>` and `@descendants:<action>`
  entries in `[actions.<name>].after` alongside same-Work action names.
- `wio next` blocks only the actions whose `after` lists
  `@dependencies:<action>` or `@descendants:<action>`, leaving earlier actions
  such as `define` ready on dependent Works.
- This repository's `.agents/wio/config.toml` declares
  `after = ["define", "@dependencies:deliver", "@descendants:deliver"]` on
  `[actions.deliver]`.

## Glossary

- **Scoped `after` reference**: A string of the form `@dependencies:<action>`
  or `@descendants:<action>` in `[actions.<name>].after`, meaning the action
  cannot start until every Work in `depends_on` (or every descendant Work) has
  completed `<action>`.

## Non-Goals

- Changing `invalidated_by` semantics (which already supports
  `@dependencies:<action>` and `@descendants:<action>`).
- Supporting arbitrary cross-Work action queries beyond `@dependencies:` and
  `@descendants:`.

## Assumptions

None.

## Mechanisms

- `src/wio/config/`: validates `[actions.<name>].after` entries, accepting
  known same-Work action names as well as `@dependencies:<action>` and
  `@descendants:<action>` referencing known actions.
- `src/wio/next/state.py`: replaces Work-wide `depends_on` blocking and
  hardcoded `"deliver"` parent-child blocking with per-action evaluation of
  `@dependencies:<action>` and `@descendants:<action>` in `after`.
- `.agents/wio/config.toml` (configured workflow): sets
  `after = ["define", "@dependencies:deliver", "@descendants:deliver"]` under
  `[actions.deliver]`.

The internal helper layout in `src/wio/config/` and `src/wio/next/state.py` is
provisional; the config syntax (`@dependencies:<action>`,
`@descendants:<action>`), validation errors, and `wio next` readiness semantics
are required.

## Constraints

- `wio.config` and `wio.next` must preserve the component dependency boundaries
  in [tach.toml](../../../../tach.toml) (which enforces package isolation) and
  remain read-only and deterministic. Verified at the Work level by `tach` and
  unit tests in `tests/unit/config/` and `tests/unit/next/`.

## Acceptance criteria

### **AC-1** `wio config` validates scoped references in `[actions.<name>].after`

`wio config check` accepts valid `@dependencies:<action>` and
`@descendants:<action>` entries in `after` and rejects invalid ones.

- **Given** a config where `[actions.deliver]` sets
  `after = ["define", "@dependencies:deliver", "@descendants:deliver"]` and
  both `define` and `deliver` are declared actions.
- **When** `wio config check` runs.
- **Then** config validation passes with no errors.
- **Given** a config where `after` contains an unknown `@`-prefix (e.g.
  `@siblings:deliver`), an empty action name (e.g. `@dependencies:`), or an
  unknown target action (e.g. `@dependencies:nonexistent`).
- **When** `wio config check` runs.
- **Then** config validation fails with a diagnostic naming the invalid entry.
- Existing validation of same-Work action names and same-Work `after` cycles is
  preserved.

### **AC-2** `wio next` blocks only actions with unsatisfied `@dependencies:<action>`

An action without `@dependencies:` in `after` is never blocked by `depends_on`,
while an action with `@dependencies:<target>` is blocked until every
`depends_on` target has completed `<target>`.

- **Given** Work `B` with `depends_on = ["A"]`, where `[actions.define]` has no
  `@dependencies:` in `after` and `[actions.deliver]` has
  `after = ["define", "@dependencies:deliver"]`, and Work `A` has not completed
  `deliver`.
- **When** `wio next` runs while Work `B` has not completed `define`.
- **Then** Work `B` is reported as **ready** at its next `define` stage (not
  blocked by `A`).
- **When** Work `B` completes `define` and enters `deliver` while Work `A` has
  not completed `deliver`.
- **Then** Work `B` is reported as **blocked** with `blocked_by = ["A"]`.
- **When** Work `A` completes `deliver`.
- **Then** Work `B` is reported as **ready** at its first `deliver` stage.
- If a `depends_on` cycle exists among Works entering an action with
  `@dependencies:<target>`, those Works are reported as **blocked** with sorted
  `blocked_by` ids.

### **AC-3** `wio next` blocks only actions with unsatisfied `@descendants:<action>`

A parent Work's action with `@descendants:<target>` in `after` is blocked until
every descendant Work has completed `<target>`, without hardcoding the action
name `"deliver"`.

- **Given** parent Work `P` with child Work `C`, and an action `ship` (or
  `deliver`) whose `after` includes `@descendants:ship` (or
  `@descendants:deliver`).
- **When** `P` is in an earlier action without `@descendants:` (e.g. `define`).
- **Then** `P` is not blocked by `C`.
- **When** `P` enters `ship` while `C` has not completed `ship`.
- **Then** `P` is reported as **blocked** with `blocked_by = ["C"]`.
- **When** `C` completes `ship`.
- **Then** `P` is reported as **ready** at its first `ship` stage.

### **AC-4** Repository config uses scoped `after` on `[actions.deliver]`

This repository's `.agents/wio/config.toml` declares
`after = ["define", "@dependencies:deliver", "@descendants:deliver"]` on
`[actions.deliver]`, and `make check` passes.

## Additional context

- This settles the open point in
  [docs/concepts.md](../../../../docs/concepts.md#15-open-points) noting that
  `after` could take `@descendants:` and `@dependencies:` instead of
  hardcoding `"delivered"`.
