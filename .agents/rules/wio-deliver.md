---
trigger: always_on
---

# Deliver Works with `wio-deliver`

- When the user asks to deliver a `wio` Work (such as `"deliver <work>"` or
  `"deliver next work"`), read `.agents/skills/wio-deliver/SKILL.md` first and
  orchestrate via `wio next --json` unless asked to work inline or already
  scoped to a single stage inside a subagent.
