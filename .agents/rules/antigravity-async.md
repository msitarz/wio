---
trigger: always_on
---

# Antigravity async and polling

- Never poll `manage_subagents` or `manage_task` in a loop.
- After calling `invoke_subagent`, or when `run_command` moves to a background
  task, either perform one batch of genuinely independent work or stop calling
  tools and end your turn to wait for reactive wakeup.
- If a timeout guard is needed while waiting, call `schedule` once with
  `TimerCondition: "any"` and end your turn immediately with no other tool
  calls.
