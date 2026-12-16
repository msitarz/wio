# AGENTS.md

wio (work-it-out) is a configurable, stage-gated workflow engine for AI agents.
Use the terms in `GLOSSARY.md` (nearest `GLOSSARY.md` wins; nearer `README.md`
adds to farther ones).

## Starting a session

- Run `wio next` to see which Work, action, and stage to work on next (including
  parallel Works and fresh-session or human-judged gates).
- For a Work stage, run `wio context <work> <action> <stage>` first and again
  after compaction; it delivers the contract, stage goal/skill, and rules.
- For small changes with no design decisions (no Work contract), run
  `wio rules list` (or `--path <file>`) to see the applicable coding and
  writing rules.

## Commands

Use `make` (`make help` lists all targets) and `uv run` for single tools:

- Use `uv run --no-sync <tool>` and `UV_NO_SYNC=1 UV_OFFLINE=1 make <target>`
  when the environment is already installed and network access is restricted;
  sync after dependency changes (`make install`).
- `make install`: sync the environment (`uv sync --locked`) and install git
  hooks.
- `make changed`: run lint hooks on files changed against `BASE` (default
  `main`).
- `make check`: run every hook (`ruff`, `pyrefly`, `complexipy`, `tach`,
  `jscpd`, `rumdl`, `typos`) and the fast tests (95% coverage gate). Prefer
  `make changed`, `make lint FILES="..."`, or targeted `uv run --no-sync`
  checks while iterating, let `git commit` hooks check each commit, and run
  `make check` once before pushing unless the final code commit (`prek`) or
  `implementation-review` already passed it and only docs or contract
  retirement changed since.
- `make slow`: slow subprocess and packaging tests (CI runs this).
- `uv add [--dev] <package>`: change dependencies; never edit `uv.lock` by hand.

## Git and pull requests

- Follow Conventional Commits and end every commit with exact `wio trailers`
  output (`Wio-Work: none` when a commit belongs to no Work); never hand-type
  `Wio-*` lines or skip hooks (`--no-verify`). Fresh agent reviewers record
  their own gate result (`wio trailers --result`) and commit directly.
- Keep commits small, one concern each, and commit once checks pass.
- Never push to `main`: branch, run `make check`, push, and use `gh pr create`
  with a Conventional Commit title.
- Fill in `.github/PULL_REQUEST_TEMPLATE.md`, delete every HTML comment, and do
  not add `Wio-*` records to the PR body (the Records workflow copies them from
  commits).
