#!/bin/sh
# Post-edit hook shared by Claude Code, OpenAI Codex CLI, and Antigravity.
#
# Usage: scripts/post-edit-hook.sh <claude|codex|antigravity>
#
# Reads the harness's PostToolUse JSON payload from stdin, auto-formats edited
# Python and Markdown files (including shell edits via `sed`/`gsed`,
# `awk`/`gawk`, `perl`, `sd`, `python -c`, `tee`, `mv`, `cp`, or redirection),
# runs fast per-file checks (`ruff`, `complexipy`, `pyrefly`, targeted `pytest`,
# `rumdl`, new lint/type suppression detection), and runs matching wio checks
# (`config`, `rules`, `templates`, `contracts`). Reports issues using each
# harness's native protocol:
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

repo_root=$(pwd -P)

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

extract_shell_command() {
  printf '%s' "$payload" | jq -r '
    if (.error // "") != "" then
      empty
    else
      (.toolCall.args.CommandLine // .tool_input.command // .tool_input.cmd // empty)
      | select(type == "string" and length > 0)
    end
  ' 2>/dev/null || true
}

has_unquoted_redirection() {
  printf '%s\n' "$1" | awk '
    BEGIN { found = 0 }
    {
      s = $0
      n = length(s)
      q = ""
      for (i = 1; i <= n; i++) {
        c = substr(s, i, 1)
        if (q != "") {
          if (q == "\"" && c == "\\" && i < n) {
            i++
          } else if (c == q) {
            q = ""
          }
        } else if (c == "'"'"'" || c == "\"") {
          q = c
        } else if (c == "\\" && i < n) {
          i++
        } else if (c == ">") {
          if (i < n && substr(s, i + 1, 1) == ">") {
            i++
          }
          if (i < n && substr(s, i + 1, 1) == "&") {
            continue
          }
          j = i + 1
          while (j <= n && substr(s, j, 1) ~ /[ \t]/) {
            j++
          }
          target = ""
          tq = ""
          while (j <= n) {
            tc = substr(s, j, 1)
            if (tq != "") {
              if (tc == tq) {
                tq = ""
              } else {
                target = target tc
              }
            } else if (tc == "'"'"'" || tc == "\"") {
              tq = tc
            } else if (tc ~ /[ \t\r\n;|&()<>]/) {
              break
            } else {
              target = target tc
            }
            j++
          }
          if (target != "" && target !~ /^\/dev\//) {
            found = 1
            exit 0
          }
        }
      }
    }
    END { exit(found ? 0 : 1) }
  '
}

is_python_file_edit() {
  printf '%s\n' "$1" | grep -Eq '(^|[;&|(])[[:space:]]*(uv[[:space:]]+run[[:space:]]+([^;&|]*[[:space:]])?)?python([0-9.]*)?[[:space:]]+' \
    && printf '%s\n' "$1" | grep -Eq '(\.write_text\(|\.write_bytes\(|\.write\(|\.writelines\(|open\([^)]*['"'"'"][wax]|open\([^)]*mode=['"'"'"][wax]|open\([^)]*['"'"'"]r\+|os\.replace\(|shutil\.(move|copy)|fileinput|inplace[[:space:]]*=[[:space:]]*True)'
}

is_shell_edit_command() {
  flat=$(printf '%s' "$1" | tr '\n' ' ')
  # In-place sed / gsed
  if printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*g?sed[[:space:]]+([^;&|]*[[:space:]])?(-[[:alpha:]]*i([[:space:]'"'"'".=]|$)|--in-place([[:space:]=]|$))'; then
    return 0
  fi
  # In-place awk / gawk
  if printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*g?awk[[:space:]]+([^;&|]*[[:space:]])?(-i[[:space:]]*inplace|--include[[:space:]=]inplace)([^[:alnum:]_]|$)'; then
    return 0
  fi
  # In-place perl
  if printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*perl[[:space:]]+([^;&|]*[[:space:]])?-[[:alpha:]]*i([[:space:]'"'"'".=]|$)'; then
    return 0
  fi
  # In-place sd (excluding preview mode)
  if printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*sd[[:space:]]+' \
    && ! printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*sd[[:space:]]+([^;&|]*[[:space:]])?(-[[:alpha:]]*p|--preview)([^[:alnum:]_-]|$)'; then
    return 0
  fi
  # Python one-liners or heredocs writing files
  if is_python_file_edit "$flat"; then
    return 0
  fi
  # tee, mv, cp at command boundary
  if printf '%s\n' "$flat" | grep -Eq '(^|[;&|(])[[:space:]]*(tee|mv|cp)[[:space:]]+'; then
    return 0
  fi
  # Unquoted output redirection (> or >>) to a non-/dev/ file
  has_unquoted_redirection "$1"
}

extract_candidate_tokens() {
  printf '%s\n' "$1" | awk '
    function emit_inner_quotes(str,   m, k, ch, iq, buf) {
      m = length(str)
      iq = ""
      buf = ""
      for (k = 1; k <= m; k++) {
        ch = substr(str, k, 1)
        if (iq != "") {
          if (ch == "\\" && k < m) {
            k++
            buf = buf substr(str, k, 1)
          } else if (ch == iq) {
            if (buf != "") print buf
            buf = ""
            iq = ""
          } else {
            buf = buf ch
          }
        } else if (ch == "'"'"'" || ch == "\"") {
          iq = ch
          buf = ""
        }
      }
    }
    {
      s = $0
      n = length(s)
      i = 1
      tok = ""
      in_tok = 0
      q = ""
      while (i <= n) {
        c = substr(s, i, 1)
        if (q != "") {
          if (c == q) {
            q = ""
          } else if (q == "\"" && c == "\\" && i < n) {
            i++
            tok = tok substr(s, i, 1)
          } else {
            tok = tok c
          }
          in_tok = 1
        } else if (c == "'"'"'" || c == "\"") {
          q = c
          in_tok = 1
        } else if (c ~ /[ \t\r\n;|&()<>]/) {
          if (in_tok) {
            print tok
            emit_inner_quotes(tok)
            tok = ""
            in_tok = 0
          }
        } else if (c == "\\" && i < n) {
          i++
          tok = tok substr(s, i, 1)
          in_tok = 1
        } else {
          tok = tok c
          in_tok = 1
        }
        i++
      }
      if (in_tok) {
        print tok
        emit_inner_quotes(tok)
      }
    }
  '
}

is_checkable_file() {
  case "$1" in
    *.py|*.pyi|*.md|*/.agents/wio/*) return 0 ;;
    *) return 1 ;;
  esac
}

extract_shell_edit_paths() {
  case "$payload" in
    *sed*|*awk*|*perl*|*python*|*sd*|*tee*|*\>*|*mv*|*cp*) ;;
    *) return 0 ;;
  esac

  shell_cmd=$(extract_shell_command)
  [ -n "$shell_cmd" ] || return 0
  is_shell_edit_command "$shell_cmd" || return 0

  found_tokens=""
  tokens=$(extract_candidate_tokens "$shell_cmd")
  while IFS= read -r tok; do
    [ -n "$tok" ] || continue
    case "$tok" in
      -*) continue ;;
    esac
    case "$tok" in
      /*) candidate="$tok" ;;
      *) candidate="$PWD/$tok" ;;
    esac
    if [ -f "$candidate" ] && is_checkable_file "$candidate" && is_in_repo "$candidate"; then
      if [ -n "$found_tokens" ]; then
        found_tokens=$(printf '%s\n%s' "$found_tokens" "$candidate")
      else
        found_tokens="$candidate"
      fi
    fi
  done <<EOF
$tokens
EOF

  if [ -n "$found_tokens" ]; then
    printf '%s\n' "$found_tokens" | awk '!seen[$0]++'
    return 0
  fi

  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    {
      git diff --name-only 2>/dev/null
      git ls-files --others --exclude-standard 2>/dev/null
    } | awk '!seen[$0]++' | while IFS= read -r rel; do
      [ -n "$rel" ] || continue
      candidate="$repo_root/$rel"
      if [ -f "$candidate" ] && is_checkable_file "$candidate"; then
        printf '%s\n' "$candidate"
      fi
    done
  fi
}

is_in_repo() {
  file="$1"
  case "$file" in
    "$PWD"/*|"$repo_root"/*) return 0 ;;
  esac
  fdir=$(cd "$(dirname "$file")" 2>/dev/null && pwd -P) || return 1
  case "$fdir" in
    "$repo_root"|"$repo_root"/*) return 0 ;;
    *) return 1 ;;
  esac
}

repo_relative_path() {
  file="$1"
  case "$file" in
    "$repo_root"/*)
      printf '%s\n' "${file#"$repo_root"/}"
      return 0
      ;;
    "$PWD"/*)
      printf '%s\n' "${file#"$PWD"/}"
      return 0
      ;;
  esac
  fdir=$(cd "$(dirname "$file")" 2>/dev/null && pwd -P) || return 1
  fbase=$(basename "$file")
  case "$fdir" in
    "$repo_root")
      printf '%s\n' "$fbase"
      return 0
      ;;
    "$repo_root"/*)
      printf '%s/%s\n' "${fdir#"$repo_root"/}" "$fbase"
      return 0
      ;;
  esac
  return 1
}

errors=""
append_error() {
  if [ -n "$errors" ]; then
    errors=$(printf '%s\n\n%s' "$errors" "$1")
  else
    errors="$1"
  fi
}

run_tool_check() {
  label="$1"
  shift
  out=$("$@" 2>/dev/null)
  rc=$?
  if [ "$rc" -eq 1 ] && [ -n "$out" ]; then
    append_error "$(printf '[%s]\n%s' "$label" "$out")"
  fi
}

check_suppressions() {
  file="$1"
  if git rev-parse --verify HEAD >/dev/null 2>&1 \
    && git ls-files --error-unmatch -- "$file" >/dev/null 2>&1; then
    lines=$(git diff -U0 HEAD -- "$file" 2>/dev/null | sed -n 's/^+\([^+].*\)/\1/p; s/^+$//p')
  else
    lines=$(cat "$file")
  fi
  [ -n "$lines" ] || return 0

  found=$(printf '%s\n' "$lines" | awk '
    {
      line = $0
      n = length(line)
      q = ""
      comment = ""
      for (i = 1; i <= n; i++) {
        c = substr(line, i, 1)
        if (q != "") {
          if (c == "\\" && i < n) {
            i++
            continue
          }
          if (c == q) {
            q = ""
          }
        } else if (c == "\"" || c == "'"'"'") {
          q = c
        } else if (c == "#") {
          comment = substr(line, i)
          break
        }
      }
      if (comment ~ /^#[ \t]*(noqa|type:[ \t]*ignore|pyrefly:[ \t]*ignore)([^A-Za-z0-9_-]|$)/) {
        print line
      }
    }
  ')
  if [ -n "$found" ]; then
    append_error "$(printf '[suppression] New lint/type suppression comment in %s (fix the root cause per python.PYT005):\n%s' "$file" "$found")"
  fi
}

resolve_pytest_target() {
  rel=$(repo_relative_path "$1") || return 1
  case "$rel" in
    tests/packaging/*|tests/fixtures/*)
      return 1
      ;;
    tests/*/test_*.py|tests/test_*.py)
      printf '%s\n' "$1"
      return 0
      ;;
    src/wio/*/__init__.py|src/wio/__init__.py)
      return 1
      ;;
    src/wio/*.py)
      sub=${rel#src/wio/}
      sub_dir=$(dirname "$sub")
      sub_base=$(basename "$sub")
      if [ "$sub_dir" = "." ]; then
        candidate="$repo_root/tests/unit/test_$sub_base"
      else
        candidate="$repo_root/tests/unit/$sub_dir/test_$sub_base"
      fi
      if [ -f "$candidate" ]; then
        printf '%s\n' "$candidate"
        return 0
      fi
      ;;
  esac
  return 1
}

check_python_file() {
  file="$1"
  uv run ruff check --force-exclude --fix --quiet "$file" >/dev/null 2>&1 || true
  uv run ruff format --force-exclude --quiet "$file" >/dev/null 2>&1 || true

  check_suppressions "$file"
  run_tool_check "ruff" uv run ruff check --force-exclude --output-format concise "$file"
  run_tool_check "complexipy" uv run complexipy -f --plain --color no "$file"

  if [ -f "$repo_root/pyproject.toml" ]; then
    run_tool_check "pyrefly" uv run pyrefly check --config "$repo_root/pyproject.toml" --output-format min-text --color never "$file"
  else
    run_tool_check "pyrefly" uv run pyrefly check --output-format min-text --color never "$file"
  fi

  case "$file" in
    *.py)
      test_target=$(resolve_pytest_target "$file" 2>/dev/null || true)
      if [ -n "$test_target" ]; then
        run_tool_check "pytest" uv run pytest -q --no-header --tb=line "$test_target"
      fi
      ;;
  esac
}

check_markdown_file() {
  file="$1"
  uv run rumdl check --fix --quiet "$file" >/dev/null 2>&1 || true
  run_tool_check "rumdl" uv run rumdl check --output-format concise "$file"
}

check_config=0
check_rules=0
check_templates=0
check_contracts=0

paths=$(extract_paths)
if [ -z "$paths" ]; then
  paths=$(extract_shell_edit_paths)
fi

if [ -n "$paths" ]; then
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    if [ "$mode" = "codex" ]; then
      case "$f" in
        /*) ;;
        *) f="$PWD/$f" ;;
      esac
    fi

    if [ -f "$f" ] && is_in_repo "$f"; then
      case "$f" in
        *.py|*.pyi) check_python_file "$f" ;;
        *.md) check_markdown_file "$f" ;;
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
    jq -n --arg msg "$errors" '{overwriteResult: ("File saved, but post-edit checks reported issues:\n" + $msg)}'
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
