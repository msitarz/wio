<!-- wio
code = "ACC011"
name = "name-each-scenario"
-->

When an acceptance criterion uses Given/When/Then scenarios, group each
scenario under its own `#### <Scenario>` subheading instead of chaining
multiple Given/When/Then blocks in a single list.

Why: Named scenario subheadings match the contract templates, keep preconditions
and assertions scoped to one scenario, and let authors and reviewers scan and
verify each case independently without affecting `AC-N` item-id parsing.
