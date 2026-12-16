#!/bin/sh
# Launcher for `scripts/post_edit_hook.py` that prefers the repo's `.venv`
# Python (avoiding macOS `/usr/bin/python3` 3.9 under minimal hook PATHs).
dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ -x "$dir/.venv/bin/python" ]; then
  exec "$dir/.venv/bin/python" -S "$dir/scripts/post_edit_hook.py" "$@"
fi
exec python3 -S "$dir/scripts/post_edit_hook.py" "$@"
