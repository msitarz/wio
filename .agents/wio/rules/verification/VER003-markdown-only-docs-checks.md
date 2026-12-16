<!-- wio
code = "VER003"
name = "markdown-only-docs-checks"
-->

When only Markdown files changed, rely on `prek` or run `uv run --no-sync
rumdl check`, `typos`, `wio contracts check`, and `wio rules check` once without
running `make changed` back-to-back; skip `pytest` and `make check`.

Why: Documentation-only edits cannot break Python behavior, so running the
test suite wastes time and context.
