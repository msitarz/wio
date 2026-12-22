---
trigger: always_on
---

# Antigravity worker hygiene

- Run `wio context <work> <action> <stage>`; when a file path is returned, read
  the printed file path with `read_file` (continuing if truncated).
- Locate unfamiliar paths with `rg --files` or `rg` before calling `read_file`;
  never guess paths or run `find` over `__pycache__`.
- Re-read a file with `read_file` before calling `edit_file` if `ruff --fix`,
  formatting, or a hook may have modified it.
- Pass `-q` to `pytest` and inspect diffs incrementally (`git show <sha> --stat`
  plus `read_file` or `git show <sha> -- <file>` for 1–2 files at a time, never
  directory-wide `git show`, bare `git show <sha>`, or `git diff main..HEAD`).
- Do not chain multiple `wio describe ... --inline` calls in one command.
- Skip standalone final `git status` turns after `git commit` succeeds.
- Group coordinator `update_steps` checklists by phase pair so they stay at
  or below 12 items.
