---
trigger: always_on
---

# Antigravity worker hygiene

- Run `wio context <work> <action> <stage> --output` and read the printed path
  with `read_file` (fits within one call) instead of letting `run_command`
  overflow `stdout`.
- Locate unfamiliar paths with `find` or `rg` before calling `read_file`; never
  guess paths.
- Re-read a file with `read_file` before calling `edit_file` if `ruff --fix`,
  formatting, or a hook may have modified it.
- Pass `--items` to `wio trailers` without spaces (`--items AC-1,AC-2`).
- Skip standalone final `git status` turns after `git commit` succeeds.
