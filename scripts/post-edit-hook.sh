#!/bin/sh
# Post-edit hook shared by Claude Code, OpenAI Codex CLI, and Antigravity.
#
# Usage: scripts/post-edit-hook.sh <claude|codex|antigravity>
#
# Reads the harness's PostToolUse JSON payload from stdin, auto-formats edited
# Python and Markdown files, and runs matching wio checks (config, rules,
# templates, contracts). Reports check failures using each harness's native protocol:
#   - antigravity: prints JSON (`{}` or `{"overwriteResult": "..."}`) and exits 0.
#   - claude/codex: writes diagnostics to stderr and exits 2 (exit 0 on pass).

set -u

export UV_NO_SYNC="${UV_NO_SYNC:-1}"
export UV_OFFLINE="${UV_OFFLINE:-1}"

mode=${1:-claude}
payload=$(cat)

if [ "$mode" = "antigravity" ]; then
  hook_cwd=$(printf '%s' "$payload" | jq -r '.cwd // empty' 2>/dev/null || true)
  if [ -n "$hook_cwd" ] && [ -d "$hook_cwd" ]; then
    cd "$hook_cwd" || exit 0
  else
    cd .. || exit 0
  fi
fi

extract_paths() {
  printf '%s' "$payload" | jq -r '
    if (.error // "") != "" then
      empty
    else
      [
        .toolCall.args.Path?,
        .toolCall.args.TargetFile?,
        .tool_response.filePath?,
        .tool_input.file_path?,
        (.tool_response.files_modified // empty | .[]?),
        (.tool_input.operations // empty | .[]? | .path?),
        ((.tool_input.patch // .tool_input.input // empty)
          | select(type == "string")
          | [match("\\*\\*\\* (?:Add|Update) File: ([^\\r\\n]+)"; "g") | .captures[0].string]
          | .[])
      ]
      | map(select(type == "string" and length > 0))
      | unique
      | .[]
    end
  ' 2>/dev/null || true
}

check_config=0
check_rules=0
check_templates=0
check_contracts=0

paths=$(extract_paths)

if [ -n "$paths" ]; then
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    if [ "$mode" = "codex" ]; then
      case "$f" in
        /*) ;;
        *) f="$PWD/$f" ;;
      esac
    fi

    if [ -f "$f" ]; then
      case "$f" in
        *.py|*.pyi)
          uv run ruff check --fix --quiet "$f" >/dev/null 2>&1 || true
          uv run ruff format --quiet "$f" >/dev/null 2>&1 || true
          ;;
        *.md)
          uv run rumdl check --fix --quiet "$f" >/dev/null 2>&1 || true
          ;;
      esac
    fi

    case "$f" in
      */.agents/wio/config.toml) check_config=1 ;;
      */.agents/wio/rules/*.md|*/.agents/wio/rules/*.toml) check_rules=1 ;;
      */.agents/wio/templates/*.md) check_templates=1 ;;
      */.agents/wio/works/*.md) check_contracts=1 ;;
    esac
  done <<EOF
$paths
EOF
fi

errors=""
append_error() {
  if [ -n "$errors" ]; then
    errors=$(printf '%s\n\n%s' "$errors" "$1")
  else
    errors="$1"
  fi
}

run_wio_check() {
  out=$(uv run wio "$1" check 2>/dev/null)
  rc=$?
  if [ "$rc" -eq 1 ]; then
    append_error "$out"
  fi
}

[ "$check_config" -eq 1 ] && run_wio_check config
[ "$check_rules" -eq 1 ] && run_wio_check rules
[ "$check_templates" -eq 1 ] && run_wio_check templates
[ "$check_contracts" -eq 1 ] && run_wio_check contracts

if [ "$mode" = "antigravity" ]; then
  if [ -n "$errors" ]; then
    jq -n --arg msg "$errors" '{overwriteResult: ("File saved, but wio check failed:\n" + $msg)}'
  else
    printf '{}\n'
  fi
  exit 0
fi

if [ -n "$errors" ]; then
  printf '%s\n' "$errors" >&2
  exit 2
fi

exit 0
