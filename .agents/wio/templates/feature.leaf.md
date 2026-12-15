<!-- wio
kind = "feature"
shape = "leaf"
description = "A capability delivered directly as one coherent outcome."

[actions]
define = "define-feature"
deliver = "typed-boundary"
amend = "amend-contract"
ratify = "ratify-contract"
fix = "fix-work"

[contract]
roots = []
depends_on = []
-->

# <Work name>

<!--
Write each section for the rules this stage's bundle lists.
Delete a section or a heading that has nothing under it, unless it is
required. Use the `direct` template for small, declarative, or single-boundary
changes that need no architecture or wiring stages, or `minimal` when neither
`wio describe` nor `README.md` / `GLOSSARY.md` needs updates.
-->

## Purpose <!-- wio: required -->

<!-- Why this change is needed. -->

## Goals <!-- wio: required, items>=1 -->

<!-- The capabilities this Work makes possible. -->

## Glossary

<!-- Terms whose meaning in this Work could be read more than one way. -->

## Non-Goals

<!-- What this Work deliberately does not do. -->

## Assumptions <!-- wio: required -->

<!-- What this Work takes as true without having confirmed it, with ids
     (A-1, A-2, ...), or "None." -->

## Mechanisms

<!-- The tools, packages, modules or data structures central to the
     solution, and their roles. -->

## Constraints

<!-- The constraints this Work adds to the ones it inherits. -->

## Visuals

<!-- Before and after diagrams of what the Work changes. -->

## Acceptance criteria <!-- wio: required, items>=1, pattern=AC-\d+ -->

<!-- The independently assessable conditions that establish the outcome. -->

<!-- Example:

### **AC-1** Executed purchases update cash and positions correctly

Applying a valid purchase fill produces a successor portfolio reflecting the
purchased quantity, execution price, and fees.

#### Purchase with fees

- **Given** a portfolio with USD 1,000 cash and no positions.
- **When** a fill purchases two shares of XYZ at USD 100 each, with a total fee
  of USD 5.
- **Then** the successor portfolio contains USD 795 cash and two shares of XYZ.
-->

## Additional context

<!-- Context, risks and links the Work needs that fit nowhere above. -->
