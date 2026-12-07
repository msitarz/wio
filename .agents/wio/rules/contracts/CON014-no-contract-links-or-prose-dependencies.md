<!-- wio
code = "CON014"
name = "no-contract-links-or-prose-dependencies"
-->

Never link to another Work contract (any file under the Works directory) or
restate dependencies or parent-child relationships in a contract's body; let
`depends_on` and directory nesting be the sole source of truth for the Work
graph. Link only to lasting repository files such as source files, `README.md`,
`GLOSSARY.md`, or configuration files, and state any prerequisite capability in
terms of the interface or behavior relied on.

Why: Contracts are ephemeral and deleted on retirement, so contract-to-contract
links break documentation checks and prose dependency mentions duplicate
metadata, drift, and cause unnecessary merge conflicts across parallel Works.
