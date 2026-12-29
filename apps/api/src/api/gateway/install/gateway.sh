#!/usr/bin/env bash
# Hub William unified gateway CLI installer.
#
#   curl -fsSL https://hub-william.site/tools/@default/gateway.sh | bash -s -- 'YOUR_GATEWAY_KEY'

set -euo pipefail

# Replaced by the Hub William server at request time.
base_url='__HUB_WILLIAM_BASE_URL__'
if [[ "$base_url" == "__HUB_WILLIAM_"*"__" ]]; then
  base_url="${HUB_WILLIAM_GATEWAY_URL:-http://localhost:8080}"
fi

# provider-catalogue: begin (generated)
MANAGED_PROVIDER_IDS=('hub-codex' 'hub-claude' 'hub-gemini' 'hub-grok' 'hub-deepseek' 'hub-groq')
PROVIDER_KEYS=('codex' 'claude' 'gemini' 'grok' 'deepseek' 'groq')
PROVIDER_HUB_IDS=('hub-codex' 'hub-claude' 'hub-gemini' 'hub-grok' 'hub-deepseek' 'hub-groq')
PROVIDER_NAMES=('Hub William · ChatGPT' 'Hub William · Claude' 'Hub William · Gemini' 'Hub William · Grok' 'Hub William · DeepSeek' 'Hub William · Groq')
PROVIDER_BASE_PATHS=('/gateway/openai/v1' '/gateway/claude/v1' '/gateway/gemini/v1beta' '/gateway/grok/v1' '/gateway/deepseek' '/gateway/groq/v1')
PROVIDER_MODELS_PATHS=('/gateway/openai/v1/models' '/gateway/claude/v1/models?limit=1000' '/gateway/gemini/v1beta/models' '/gateway/grok/v1/models' '/gateway/deepseek/models' '/gateway/groq/v1/models')
OPENCODE_NPMS=('@ai-sdk/openai' '@ai-sdk/anthropic' '@ai-sdk/google' '@ai-sdk/openai' '@ai-sdk/openai' '@ai-sdk/openai')
OPENCODE_AUTHS=('api_key' 'auth_token' 'bearer_header' 'api_key' 'api_key' 'api_key')
OPENCODE_EFFORT_OPTIONS=('reasoningEffort' 'effort' '' '' '' '')
OPENCODE_DEFAULT_PROVIDERS=('codex' 'claude')
OMP_APIS=('openai-responses' 'anthropic-messages' 'google-generative-ai' 'openai-responses' 'openai-responses' 'openai-responses')
CODEX_BASE_PATH='/gateway/openai/v1'
CODEX_WIRE_API='responses'
CLAUDE_BASE_PATH='/gateway/claude'
AGY_BASE_PATH='/gateway/gemini'
AGY_MODEL_PROVIDER='gemini'
GROK_BASE_PATH='/gateway/grok/v1'
GROK_RETIRED_MODEL_KEY='grok-build'
OPENCODE_CODEX_METADATA='gpt-6-astra|GPT-6 Astra|low,medium,high,xhigh,max,ultra
gpt-6-sol|GPT-6 Sol|low,medium,high,xhigh,max,ultra
gpt-6-luna|GPT-6 Luna|low,medium,high,xhigh,max
gpt-5.6-sol|GPT-5.6 Sol|low,medium,high,xhigh,max,ultra
gpt-5.6-terra|GPT-5.6 Terra|low,medium,high,xhigh,max,ultra
gpt-5.6-luna|GPT-5.6 Luna|low,medium,high,xhigh,max'
# provider-catalogue: end

CLIENT_IDS=('codex' 'claude' 'agy' 'grok' 'opencode' 'omp')
CLIENT_LABELS=('Codex' 'Claude Code' 'Antigravity (AGY)' 'Grok' 'OpenCode' 'OMP')
CLIENT_PATHS=('~/.codex/config.toml' '~/.claude/settings.json' '~/.gemini/antigravity-cli/settings.json' '~/.grok/config.toml' '~/.config/opencode/opencode.json' '~/.omp/agent/models.yml')
GROUP_LABELS=('Hub William configured' 'Detected' 'Not detected')

OMP_BEGIN='  # hub-william: providers begin'
OMP_END='  # hub-william: providers end'
GROK_AUTH_LABEL='Hub William'
AGY_START='# >>> hub-william agy >>>'
AGY_END='# <<< hub-william agy <<<'

api_key=''
requested_tools=''
assume_yes=0
remove_only=0
tty_in_open=0
tty_out_fd=2
home_dir="${HOME}"

usage() {
  cat >&2 <<'EOF'
Hub William gateway installer

Configure Codex, Claude Code, Antigravity (AGY), Grok, OpenCode, and OMP to
route through your Hub William gateway key.

Usage: gateway.sh [OPTIONS] [GATEWAY_KEY]

Options:
  --key KEY       Gateway API key (omit to enter it in a hidden prompt)
  --url ORIGIN    Override the server-injected gateway base URL
  --tool TOOLS    Comma-separated client IDs (codex,claude,agy,grok,opencode,omp,all)
  --yes, -y       Skip the interactive picker and apply to configured/detected clients
  --remove        Remove Hub William configuration from selected clients
  -h, --help      Show this help
EOF
}

die() {
  printf 'gateway installer: %s\n' "$*" >&2
  exit 1
}

trim_ws() {
  local value="$1"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"
  printf '%s' "$value"
}

validate_base_url() {
  local value
  value="$(trim_ws "$1")"
  value="${value%/}"
  case "$value" in
    https://?*) ;;
    http://localhost|http://localhost:*|http://127.0.0.1|http://127.0.0.1:*) ;;
    *) die "gateway URL must use HTTPS (or localhost HTTP): $value" ;;
  esac
  if [[ "$value" =~ [[:space:]\'\"] ]]; then
    die "gateway URL contains invalid characters"
  fi
  base_url="$value"
}

validate_api_key() {
  local value
  value="$(trim_ws "$1")"
  if [[ "${#value}" -lt 8 ]] || [[ "$value" =~ [[:space:]] ]]; then
    die "the Hub William API key is invalid"
  fi
  api_key="$value"
}

while (($#)); do
  case "$1" in
    --key)
      (($# >= 2)) || die "--key requires a value"
      api_key="$2"
      shift 2
      ;;
    --key=*)
      api_key="${1#--key=}"
      shift
      ;;
    --url)
      (($# >= 2)) || die "--url requires a value"
      base_url="$2"
      shift 2
      ;;
    --url=*)
      base_url="${1#--url=}"
      shift
      ;;
    --tool)
      (($# >= 2)) || die "--tool requires a value"
      if [[ -n "$requested_tools" ]]; then
        requested_tools="${requested_tools},$2"
      else
        requested_tools="$2"
      fi
      shift 2
      ;;
    --tool=*)
      if [[ -n "$requested_tools" ]]; then
        requested_tools="${requested_tools},${1#--tool=}"
      else
        requested_tools="${1#--tool=}"
      fi
      shift
      ;;
    --yes|-y)
      assume_yes=1
      shift
      ;;
    --remove)
      remove_only=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      if (($# > 0)); then
        [[ -z "$api_key" ]] || die "unexpected argument: $1"
        api_key="$1"
        shift
      fi
      (($# == 0)) || die "unexpected argument: $1"
      ;;
    -*)
      die "unknown option: $1"
      ;;
    *)
      [[ -z "$api_key" ]] || die "unexpected argument: $1"
      api_key="$1"
      shift
      ;;
  esac
done

validate_base_url "$base_url"
if [[ -n "$api_key" ]]; then
  validate_api_key "$api_key"
fi

open_tty_if_needed() {
  if ((tty_in_open)); then
    return 0
  fi
  if [[ -r /dev/tty && -w /dev/tty ]]; then
    exec 3</dev/tty
    exec 4>/dev/tty
    tty_in_open=1
    tty_out_fd=4
    return 0
  fi
  return 1
}

tty_write() {
  printf '%s' "$1" >&"$tty_out_fd"
}

use_color() {
  [[ -z "${NO_COLOR:-}" ]] && [[ -t "$tty_out_fd" ]]
}

json_escape() {
  local value="$1"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  value="${value//$'\n'/\\n}"
  value="${value//$'\r'/\\r}"
  value="${value//$'\t'/\\t}"
  printf '%s' "$value"
}

shell_quote() {
  printf "'%s'" "${1//\'/\'\\\'\'}"
}

json_runtime() {
  if command -v node >/dev/null 2>&1; then
    printf 'node'
  elif command -v python3 >/dev/null 2>&1; then
    printf 'python3'
  else
    printf 'awk'
  fi
}

shell_profile_path() {
  local shell_name
  shell_name="$(basename "${SHELL:-}")"
  case "$shell_name" in
    bash) printf '%s/.bashrc' "$home_dir" ;;
    zsh) printf '%s/.zshrc' "$home_dir" ;;
    *) printf '%s/.profile' "$home_dir" ;;
  esac
}

agy_profile_candidates() {
  local primary
  primary="$(shell_profile_path)"
  printf '%s\n' "$primary"
  for candidate in "$home_dir/.zshrc" "$home_dir/.bashrc" "$home_dir/.profile"; do
    [[ "$candidate" == "$primary" ]] || printf '%s\n' "$candidate"
  done
}

omp_models_path() {
  local agent_dir
  if [[ -n "${PI_CODING_AGENT_DIR:-}" ]]; then
    agent_dir="$PI_CODING_AGENT_DIR"
  else
    agent_dir="$home_dir/.omp/agent"
  fi
  if [[ -e "$agent_dir/models.yml" || ! -e "$agent_dir/models.yaml" ]]; then
    printf '%s/models.yml' "$agent_dir"
  else
    printf '%s/models.yaml' "$agent_dir"
  fi
}

file_contains_fixed() {
  local path="$1" needle="$2"
  [[ -f "$path" && ! -L "$path" ]] && grep -Fq "$needle" "$path" 2>/dev/null
}

opencode_has_managed_provider() {
  local path="$1" pid
  [[ -f "$path" && ! -L "$path" ]] || return 1
  for pid in "${MANAGED_PROVIDER_IDS[@]}"; do
    if grep -Eq "\"${pid}\"[[:space:]]*:" "$path" 2>/dev/null; then
      return 0
    fi
  done
  return 1
}

omp_has_managed_provider() {
  local path="$1" pid
  [[ -f "$path" && ! -L "$path" ]] || return 1
  if grep -Fq "$OMP_BEGIN" "$path" 2>/dev/null; then
    return 0
  fi
  for pid in "${MANAGED_PROVIDER_IDS[@]}"; do
    if grep -Eq "^[[:space:]]+(['\"]?)${pid}\1[[:space:]]*:" "$path" 2>/dev/null; then
      return 0
    fi
  done
  return 1
}

client_group() {
  local id="$1" path dir
  case "$id" in
    codex)
      path="$home_dir/.codex/config.toml"
      if file_contains_fixed "$path" '[model_providers.hub-william]'; then
        printf '0'
      elif command -v codex >/dev/null 2>&1 || [[ -e "$path" || -d "$home_dir/.codex" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    claude)
      path="$home_dir/.claude/settings.json"
      if file_contains_fixed "$path" 'ANTHROPIC_BASE_URL' && file_contains_fixed "$path" '/gateway/claude'; then
        printf '0'
      elif command -v claude >/dev/null 2>&1 || [[ -e "$path" || -d "$home_dir/.claude" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    agy)
      path="$home_dir/.gemini/antigravity-cli/settings.json"
      while IFS= read -r dir; do
        if file_contains_fixed "$dir" "$AGY_START" && file_contains_fixed "$dir" "$AGY_END"; then
          printf '0'
          return 0
        fi
      done < <(agy_profile_candidates)
      if command -v agy >/dev/null 2>&1 || [[ -e "$path" || -d "$home_dir/.gemini/antigravity-cli" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    grok)
      path="$home_dir/.grok/config.toml"
      if file_contains_fixed "$path" '/gateway/grok'; then
        printf '0'
      elif command -v grok >/dev/null 2>&1 || [[ -e "$path" || -d "$home_dir/.grok" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    opencode)
      dir="$home_dir/.config/opencode"
      if opencode_has_managed_provider "$dir/opencode.json" || opencode_has_managed_provider "$dir/opencode.jsonc"; then
        printf '0'
      elif command -v opencode >/dev/null 2>&1 || [[ -e "$dir/opencode.json" || -e "$dir/opencode.jsonc" || -d "$dir" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    omp)
      path="$(omp_models_path)"
      dir="$(dirname "$path")"
      if omp_has_managed_provider "$path"; then
        printf '0'
      elif command -v omp >/dev/null 2>&1 || [[ -e "$path" || -e "$dir/models.json" || -d "$dir" || -d "$(dirname "$dir")" ]]; then
        printf '1'
      else
        printf '2'
      fi
      ;;
    *)
      printf '2'
      ;;
  esac
}

ensure_parent_dir() {
  local dir
  dir="$(dirname "$1")"
  if [[ ! -d "$dir" ]]; then
    mkdir -p "$dir"
    chmod 700 "$dir"
  fi
}

atomic_write() {
  local path="$1" content="$2" tmp backup
  [[ ! -L "$path" ]] || { printf 'refusing to replace symlink: %s\n' "$path" >&2; return 1; }
  ensure_parent_dir "$path"
  if [[ -f "$path" ]]; then
    backup="${path}.hub-william.bak"
    if [[ ! -e "$backup" ]]; then
      cp -p "$path" "$backup"
      chmod 600 "$backup"
    fi
  fi
  tmp="$(mktemp "$(dirname "$path")/.hub-william.XXXXXX")"
  printf '%s' "$content" > "$tmp"
  chmod 600 "$tmp"
  mv -f "$tmp" "$path"
}

run_awk_on_text() {
  local text="$1"
  shift
  local tmp
  tmp="$(mktemp "${TMPDIR:-/tmp}/hub-william-awk.XXXXXX")"
  printf '%s' "$text" > "$tmp"
  awk "$@" "$tmp"
  local rc=$?
  rm -f "$tmp"
  return "$rc"
}

upsert_toml_top_and_table() {
  local text="$1" top_key="$2" top_val="$3" table="$4" kv_lines="$5"
  local kv_file
  kv_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-toml.XXXXXX")"
  printf '%s\n' "$kv_lines" > "$kv_file"
  run_awk_on_text "$text" -v top_key="$top_key" -v top_val="$top_val" -v table="$table" -v kv_file="$kv_file" '
    BEGIN {
      n = 0
      while ((getline line < kv_file) > 0) {
        if (line == "") continue
        sep = index(line, "\t")
        k = substr(line, 1, sep - 1)
        v = substr(line, sep + 1)
        keys[n] = k
        vals[n] = v
        n++
      }
      close(kv_file)
      lc = 0
    }
    {
      lines[lc++] = $0
    }
    END {
      if (top_key != "") {
        tstart = lc
        for (i = 0; i < lc; i++) {
          if (lines[i] ~ /^[[:space:]]*\[/) { tstart = i; break }
        }
        found = -1
        for (i = 0; i < tstart; i++) {
          if (lines[i] ~ ("^[[:space:]]*" top_key "[[:space:]]*=")) { found = i; break }
        }
        newline = top_key " = \"" top_val "\""
        if (found >= 0) {
          lines[found] = newline
        } else {
          for (i = lc; i > tstart; i--) lines[i] = lines[i - 1]
          lines[tstart] = newline
          lc++
        }
      }

      header = "[" table "]"
      start = -1
      for (i = 0; i < lc; i++) {
        trimmed = lines[i]
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", trimmed)
        if (trimmed == header) { start = i; break }
      }
      if (start < 0) {
        if (lc > 0 && lines[lc - 1] !~ /^[[:space:]]*$/) lines[lc++] = ""
        lines[lc++] = header
        start = lc - 1
        end = lc
      } else {
        end = lc
        for (i = start + 1; i < lc; i++) {
          if (lines[i] ~ /^[[:space:]]*\[/) { end = i; break }
        }
      }

      for (j = 0; j < n; j++) {
        k = keys[j]
        v = vals[j]
        newline = k " = \"" v "\""
        found = -1
        for (i = start + 1; i < end; i++) {
          if (lines[i] ~ ("^[[:space:]]*" k "[[:space:]]*=")) { found = i; break }
        }
        if (found >= 0) {
          lines[found] = newline
        } else {
          for (i = lc; i > end; i--) lines[i] = lines[i - 1]
          lines[end] = newline
          end++
          lc++
        }
      }

      for (i = 0; i < lc; i++) print lines[i]
    }
  '
  local rc=$?
  rm -f "$kv_file"
  return "$rc"
}

remove_toml_entries() {
  local text="$1" top_key="$2" top_val="$3" table="$4" drop_table="$5" keys_csv="$6"
  run_awk_on_text "$text" \
    -v top_key="$top_key" -v top_val="$top_val" \
    -v table="$table" -v drop_table="$drop_table" -v keys_csv="$keys_csv" '
    BEGIN {
      n = split(keys_csv, drop_keys, ",")
      lc = 0
    }
    { lines[lc++] = $0 }
    END {
      tstart = lc
      for (i = 0; i < lc; i++) {
        if (lines[i] ~ /^[[:space:]]*\[/) { tstart = i; break }
      }
      for (i = 0; i < lc; i++) {
        if (top_key != "" && i < tstart && lines[i] ~ ("^[[:space:]]*" top_key "[[:space:]]*=[[:space:]]*\"" top_val "\"")) {
          skip[i] = 1
        }
      }

      header = "[" table "]"
      start = -1
      for (i = 0; i < lc; i++) {
        trimmed = lines[i]
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", trimmed)
        if (trimmed == header) { start = i; break }
      }
      if (start >= 0) {
        end = lc
        for (i = start + 1; i < lc; i++) {
          if (lines[i] ~ /^[[:space:]]*\[/) { end = i; break }
        }
        if (drop_table == "1") {
          s = start
          while (s > 0 && lines[s - 1] ~ /^[[:space:]]*$/) s--
          for (i = s; i < end; i++) skip[i] = 1
        } else {
          kept = 0
          for (i = start + 1; i < end; i++) {
            matched = 0
            for (j = 1; j <= n; j++) {
              if (drop_keys[j] != "" && lines[i] ~ ("^[[:space:]]*" drop_keys[j] "[[:space:]]*=")) {
                matched = 1
                skip[i] = 1
                break
              }
            }
            if (!matched && lines[i] !~ /^[[:space:]]*(#.*)?$/) kept++
          }
          if (kept == 0) {
            s = start
            while (s > 0 && lines[s - 1] ~ /^[[:space:]]*$/) s--
            for (i = s; i < end; i++) skip[i] = 1
          }
        }
      }

      for (i = 0; i < lc; i++) {
        if (!skip[i]) print lines[i]
      }
    }
  '
}

upsert_managed_block() {
  local text="$1" start="$2" end="$3" body="$4"
  local body_file
  body_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-block.XXXXXX")"
  printf '%s\n' "$body" > "$body_file"
  run_awk_on_text "$text" -v start="$start" -v end="$end" -v body_file="$body_file" '
    BEGIN {
      block = start "\n"
      while ((getline l < body_file) > 0) block = block l "\n"
      close(body_file)
      block = block end
      lc = 0
    }
    { lines[lc++] = $0 }
    END {
      s = -1; e = -1
      for (i = 0; i < lc; i++) {
        if (s < 0 && lines[i] == start) s = i
        if (lines[i] == end) e = i
      }
      if (s < 0 && e < 0) {
        for (i = 0; i < lc; i++) print lines[i]
        if (lc > 0 && lines[lc - 1] !~ /^[[:space:]]*$/) print ""
        print block
      } else if (s >= 0 && e >= s) {
        for (i = 0; i < s; i++) print lines[i]
        print block
        for (i = e + 1; i < lc; i++) print lines[i]
      } else {
        exit 2
      }
    }
  '
  local rc=$?
  rm -f "$body_file"
  return "$rc"
}

remove_managed_block() {
  local text="$1" start="$2" end="$3"
  run_awk_on_text "$text" -v start="$start" -v end="$end" '
    BEGIN { lc = 0 }
    { lines[lc++] = $0 }
    END {
      s = -1; e = -1
      for (i = 0; i < lc; i++) {
        if (s < 0 && lines[i] == start) s = i
        if (lines[i] == end) e = i
      }
      if (s < 0 && e < 0) {
        for (i = 0; i < lc; i++) print lines[i]
        exit 0
      }
      if (s < 0 || e < s) exit 2
      for (i = 0; i < s; i++) print lines[i]
      for (i = e + 1; i < lc; i++) print lines[i]
    }
  '
}

json_strip_comments_node() {
  local raw="$1"
  node -e '
    const fs = require("fs");
    const raw = fs.readFileSync(0, "utf8");
    let out = "", inStr = false, esc = false;
    for (let i = 0; i < raw.length; i++) {
      const ch = raw[i];
      if (inStr) {
        out += ch;
        if (esc) esc = false;
        else if (ch === "\\") esc = true;
        else if (ch === "\"") inStr = false;
        continue;
      }
      if (ch === "\"") { inStr = true; out += ch; continue; }
      if (raw.slice(i, i + 2) === "//") {
        const nl = raw.indexOf("\n", i);
        i = nl === -1 ? raw.length : nl - 1;
        continue;
      }
      if (raw.slice(i, i + 2) === "/*") {
        const end = raw.indexOf("*/", i + 2);
        if (end === -1) process.exit(2);
        i = end + 1;
        continue;
      }
      out += ch;
    }
    const cleaned = out.replace(/,\s*([}\]])/g, "$1");
    JSON.parse(cleaned || "{}");
  ' <<< "$raw"
}

# Drops the comma that a removed or added line leaves before a closing brace.
drop_dangling_commas() {
  run_awk_on_text "$1" '
    NR > 1 {
      if ($0 ~ /^[[:space:]]*\}/) sub(/,[[:space:]]*$/, "", held)
      print held
    }
    { held = $0 }
    END { if (NR) print held }
  '
}

mutate_claude_json() {
  local path="$1" op="$2" claude_base="$3" key="$4"
  local existing="" runtime
  [[ -f "$path" ]] && existing="$(cat "$path")"
  runtime="$(json_runtime)"

  if [[ "$runtime" == "node" ]]; then
    printf '%s' "$existing" | node -e '
      const fs = require("fs");
      const [op, base, key] = process.argv.slice(1);
      const raw = fs.readFileSync(0, "utf8").trim();
      function stripJsonc(text) {
        let out = "", inStr = false, esc = false;
        for (let i = 0; i < text.length; i++) {
          const ch = text[i];
          if (inStr) {
            out += ch;
            if (esc) esc = false;
            else if (ch === "\\") esc = true;
            else if (ch === "\"") inStr = false;
            continue;
          }
          if (ch === "\"") { inStr = true; out += ch; continue; }
          if (text.slice(i, i + 2) === "//") {
            const nl = text.indexOf("\n", i);
            i = nl === -1 ? text.length : nl - 1;
            continue;
          }
          if (text.slice(i, i + 2) === "/*") {
            const end = text.indexOf("*/", i + 2);
            if (end === -1) throw new Error("unterminated comment");
            i = end + 1;
            continue;
          }
          out += ch;
        }
        return out.replace(/,\s*([}\]])/g, "$1");
      }
      let doc = raw ? JSON.parse(stripJsonc(raw)) : {};
      if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
        throw new Error("expected a JSON object");
      }
      if (op === "install") {
        if (doc.env === undefined) doc.env = {};
        if (!doc.env || typeof doc.env !== "object" || Array.isArray(doc.env)) {
          throw new Error("env must be a JSON object");
        }
        doc.env.ANTHROPIC_BASE_URL = base;
        doc.env.ANTHROPIC_AUTH_TOKEN = key;
        doc.env.CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY = "1";
      } else {
        if (doc.env && typeof doc.env === "object" && String(doc.env.ANTHROPIC_BASE_URL || "").includes("/gateway/claude")) {
          delete doc.env.ANTHROPIC_BASE_URL;
          delete doc.env.ANTHROPIC_AUTH_TOKEN;
          delete doc.env.CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY;
          if (Object.keys(doc.env).length === 0) delete doc.env;
        }
      }
      process.stdout.write(JSON.stringify(doc, null, 2) + "\n");
    ' "$op" "$claude_base" "$key"
    return $?
  fi

  if [[ "$runtime" == "python3" ]]; then
    printf '%s' "$existing" | python3 -c '
import json, re, sys
op, base, key = sys.argv[1], sys.argv[2], sys.argv[3]
raw = sys.stdin.read().strip()
def strip_jsonc(t):
    out, in_str, esc, i = [], False, False, 0
    while i < len(t):
        ch = t[i]
        if in_str:
            out.append(ch)
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == "\"": in_str = False
            i += 1; continue
        if ch == "\"": in_str = True; out.append(ch); i += 1; continue
        if t[i:i+2] == "//":
            nl = t.find("\n", i); i = len(t) if nl == -1 else nl; continue
        if t[i:i+2] == "/*":
            end = t.find("*/", i + 2)
            if end == -1: raise ValueError("unterminated comment")
            i = end + 2; continue
        out.append(ch); i += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(out))
doc = json.loads(strip_jsonc(raw)) if raw else {}
if not isinstance(doc, dict): raise SystemExit("expected a JSON object")
if op == "install":
    env = doc.setdefault("env", {})
    if not isinstance(env, dict): raise SystemExit("env must be a JSON object")
    env["ANTHROPIC_BASE_URL"] = base
    env["ANTHROPIC_AUTH_TOKEN"] = key
    env["CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY"] = "1"
else:
    env = doc.get("env")
    if isinstance(env, dict) and "/gateway/claude" in str(env.get("ANTHROPIC_BASE_URL") or ""):
        env.pop("ANTHROPIC_BASE_URL", None)
        env.pop("ANTHROPIC_AUTH_TOKEN", None)
        env.pop("CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY", None)
        if not env: doc.pop("env", None)
sys.stdout.write(json.dumps(doc, indent=2, sort_keys=True) + "\n")
' "$op" "$claude_base" "$key"
    return $?
  fi

  # Pure awk fallback when neither node nor python3 is available.
  if [[ "$op" == "remove" ]]; then
    if [[ -z "${existing//[[:space:]]/}" ]]; then
      printf '{}\n'
      return 0
    fi
    drop_dangling_commas "$(run_awk_on_text "$existing" '
      /ANTHROPIC_BASE_URL|ANTHROPIC_AUTH_TOKEN|CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY/ { next }
      { print }
    ')"
    return 0
  fi
  local eb ek
  eb="$(json_escape "$claude_base")"
  ek="$(json_escape "$key")"
  if [[ -z "${existing//[[:space:]]/}" ]] || [[ "${existing//[[:space:]]/}" == "{}" ]]; then
    printf '{\n  "env": {\n    "ANTHROPIC_AUTH_TOKEN": "%s",\n    "ANTHROPIC_BASE_URL": "%s",\n    "CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY": "1"\n  }\n}\n' "$ek" "$eb"
    return 0
  fi
  if printf '%s' "$existing" | grep -Eq '"env"[[:space:]]*:'; then
    local merged
    merged="$(run_awk_on_text "$existing" -v eb="$eb" -v ek="$ek" '
      /ANTHROPIC_BASE_URL|ANTHROPIC_AUTH_TOKEN|CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY/ { next }
      !done && match($0, /"env"[[:space:]]*:[[:space:]]*\{/) {
        rest = substr($0, RSTART + RLENGTH)
        $0 = substr($0, 1, RSTART + RLENGTH - 1) \
          "\n    \"ANTHROPIC_AUTH_TOKEN\": \"" ek "\"," \
          "\n    \"ANTHROPIC_BASE_URL\": \"" eb "\"," \
          "\n    \"CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY\": \"1\"," \
          (rest ~ /^[[:space:]]*$/ ? "" : "\n    " rest)
        done = 1
      }
      { print }
      END { if (!done) exit 2 }
    ')" || return $?
    drop_dangling_commas "$merged"
  else
    run_awk_on_text "$existing" -v eb="$eb" -v ek="$ek" '
      !done && /\{/ {
        sub(/\{/, "{\n  \"env\": {\n    \"ANTHROPIC_AUTH_TOKEN\": \"" ek "\",\n    \"ANTHROPIC_BASE_URL\": \"" eb "\",\n    \"CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY\": \"1\"\n  },")
        done = 1
      }
      { print }
      END { if (!done) exit 2 }
    '
  fi
}

mutate_agy_json() {
  local path="$1" op="$2" provider_name="$3"
  local existing="" runtime
  [[ -f "$path" ]] && existing="$(cat "$path")"
  runtime="$(json_runtime)"

  if [[ "$runtime" == "node" ]]; then
    printf '%s' "$existing" | node -e '
      const fs = require("fs");
      const [op, mp] = process.argv.slice(1);
      const raw = fs.readFileSync(0, "utf8").trim();
      const doc = raw ? JSON.parse(raw) : {};
      if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
        throw new Error("expected a JSON object");
      }
      if (op === "install") doc.modelProvider = mp;
      else if (doc.modelProvider === mp) delete doc.modelProvider;
      process.stdout.write(JSON.stringify(doc, null, 2) + "\n");
    ' "$op" "$provider_name"
    return $?
  fi

  if [[ "$runtime" == "python3" ]]; then
    printf '%s' "$existing" | python3 -c '
import json, sys
op, mp = sys.argv[1], sys.argv[2]
raw = sys.stdin.read().strip()
doc = json.loads(raw) if raw else {}
if not isinstance(doc, dict): raise SystemExit("expected a JSON object")
if op == "install": doc["modelProvider"] = mp
elif doc.get("modelProvider") == mp: doc.pop("modelProvider", None)
sys.stdout.write(json.dumps(doc, indent=2, sort_keys=True) + "\n")
' "$op" "$provider_name"
    return $?
  fi

  if [[ "$op" == "remove" ]]; then
    if [[ -z "${existing//[[:space:]]/}" ]]; then
      printf '{}\n'
      return 0
    fi
    run_awk_on_text "$existing" -v mp="$provider_name" '
      $0 ~ ("\"modelProvider\"[[:space:]]*:[[:space:]]*\"" mp "\"") { next }
      { print }
    '
    return 0
  fi
  local emp
  emp="$(json_escape "$provider_name")"
  if [[ -z "${existing//[[:space:]]/}" ]] || [[ "${existing//[[:space:]]/}" == "{}" ]]; then
    printf '{\n  "modelProvider": "%s"\n}\n' "$emp"
    return 0
  fi
  if printf '%s' "$existing" | grep -Eq '"modelProvider"[[:space:]]*:'; then
    run_awk_on_text "$existing" -v emp="$emp" '
      /"modelProvider"[[:space:]]*:/ {
        sub(/"modelProvider"[[:space:]]*:[[:space:]]*"[^"]*"/, "\"modelProvider\": \"" emp "\"")
      }
      { print }
    '
  else
    run_awk_on_text "$existing" -v emp="$emp" '
      !done && /\{/ {
        sub(/\{/, "{\n  \"modelProvider\": \"" emp "\",")
        done = 1
      }
      { print }
      END { if (!done) exit 2 }
    '
  fi
}

# Grok keeps the Hub key as its login. Without the Hub endpoints it would send that
# key to xAI, so the login goes before they do.
sign_out_of_grok() {
  local auth="$home_dir/.grok/auth.json" grok_bin
  file_contains_fixed "$home_dir/.grok/config.toml" "$GROK_AUTH_LABEL" || return 0
  file_contains_fixed "$auth" '"external"' || return 0
  grok_bin="$(command -v grok || printf '%s' "$home_dir/.grok/bin/grok")"
  HOME="$home_dir" "$grok_bin" logout </dev/null >/dev/null 2>&1 || true
  ! file_contains_fixed "$auth" '"external"'
}

parse_models_json() {
  local raw="$1" runtime
  runtime="$(json_runtime)"
  if [[ "$runtime" == "node" ]]; then
    printf '%s' "$raw" | node -e '
      const fs = require("fs");
      const raw = fs.readFileSync(0, "utf8");
      let payload;
      try { payload = JSON.parse(raw); } catch { process.exit(0); }
      const models = Array.isArray(payload?.data) ? payload.data : [];
      for (const m of models) {
        if (!m || typeof m !== "object" || !m.id) continue;
        const id = String(m.id).trim();
        if (!id) continue;
        const name = String(m.display_name || m.name || id).replace(/[\t\r\n]/g, " ");
        const effort = m.capabilities?.effort || {};
        const efforts = Object.entries(effort)
          .filter(([k, v]) => k !== "supported" && v && typeof v === "object" && v.supported)
          .map(([k]) => k);
        process.stdout.write(`${id}\t${name}\t${efforts.join(",")}\n`);
      }
    '
    return 0
  fi
  if [[ "$runtime" == "python3" ]]; then
    printf '%s' "$raw" | python3 -c '
import json, sys
try:
    payload = json.load(sys.stdin)
except Exception:
    raise SystemExit(0)
models = payload.get("data", []) if isinstance(payload, dict) else []
for m in models:
    if not isinstance(m, dict) or not m.get("id"):
        continue
    mid = str(m["id"]).strip()
    if not mid:
        continue
    name = str(m.get("display_name") or m.get("name") or mid).replace("\t", " ").replace("\n", " ")
    eff_cap = (m.get("capabilities") or {}).get("effort") or {}
    efforts = [
        k for k, v in eff_cap.items()
        if k != "supported" and isinstance(v, dict) and v.get("supported")
    ] if isinstance(eff_cap, dict) else []
    sys.stdout.write("%s\t%s\t%s\n" % (mid, name, ",".join(efforts)))
'
    return 0
  fi

  # Pure POSIX awk JSON array-of-objects extractor fallback.
  run_awk_on_text "$raw" '
    BEGIN {
      src = ""
    }
    { src = src $0 " " }
    END {
      pos = index(src, "\"data\"")
      if (pos == 0) exit 0
      src = substr(src, pos)
      arr = index(src, "[")
      if (arr == 0) exit 0
      src = substr(src, arr + 1)

      len = length(src)
      i = 1
      depth = 0
      in_str = 0
      esc = 0
      obj_start = 0

      while (i <= len) {
        ch = substr(src, i, 1)
        if (in_str) {
          if (esc) esc = 0
          else if (ch == "\\") esc = 1
          else if (ch == "\"") in_str = 0
          i++
          continue
        }
        if (ch == "\"") { in_str = 1; i++; continue }
        if (ch == "{") {
          if (depth == 0) obj_start = i
          depth++
        } else if (ch == "}") {
          depth--
          if (depth == 0 && obj_start > 0) {
            obj = substr(src, obj_start, i - obj_start + 1)
            emit_obj(obj)
            obj_start = 0
          }
        } else if (ch == "]" && depth == 0) {
          break
        }
        i++
      }
    }
    function extract_str(obj, key,    pat, s, rest, j, c, esc, out) {
      pat = "\"" key "\"[[:space:]]*:[[:space:]]*\""
      if (!match(obj, pat)) return ""
      rest = substr(obj, RSTART + RLENGTH)
      out = ""; esc = 0
      for (j = 1; j <= length(rest); j++) {
        c = substr(rest, j, 1)
        if (esc) { out = out c; esc = 0; continue }
        if (c == "\\") { esc = 1; continue }
        if (c == "\"") break
        out = out c
      }
      return out
    }
    function emit_obj(obj,    id, dname, nm, eff, effs, k, levels, n, idx) {
      id = extract_str(obj, "id")
      if (id == "") return
      dname = extract_str(obj, "display_name")
      nm = extract_str(obj, "name")
      if (dname != "") nm = dname
      if (nm == "") nm = id
      gsub(/[\t\r\n]/, " ", nm)
      effs = ""
      n = split("minimal,low,medium,high,xhigh,max,ultra", levels, ",")
      for (idx = 1; idx <= n; idx++) {
        k = levels[idx]
        if (obj ~ ("\"" k "\"[[:space:]]*:[[:space:]]*\\{[[:space:]]*\"supported\"[[:space:]]*:[[:space:]]*true")) {
          effs = (effs == "" ? k : effs "," k)
        }
      }
      printf "%s\t%s\t%s\n", id, nm, effs
    }
  '
}

discover_provider_models() {
  local models_path="$1" body_file status_code body
  body_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-models.XXXXXX")"
  status_code="$(curl -sS -m 12 \
    -H "Authorization: Bearer ${api_key}" \
    -H 'Accept: application/json' \
    -o "$body_file" \
    -w '%{http_code}' \
    "${base_url}${models_path}" || printf '000')"
  body="$(cat "$body_file" 2>/dev/null || true)"
  rm -f "$body_file"
  if [[ "$status_code" == "401" ]] && printf '%s' "$body" | grep -Eq '"code"[[:space:]]*:[[:space:]]*"invalid_gateway_key"'; then
    return 41
  fi
  if [[ ! "$status_code" =~ ^2 ]]; then
    return 0
  fi
  parse_models_json "$body"
}

REMEMBER_MODEL_PLUGIN_SOURCE='import fs from "node:fs";
import path from "node:path";
import os from "node:os";

const CONFIG_PATH = path.join(os.homedir(), ".config", "opencode", "opencode.json");

function updateGlobalConfig({ providerID, modelID, variant, agent, explicitVariant = true }) {
  if (!providerID || !modelID) return;

  const targetAgent = (!agent || agent === "all") ? "build" : agent;
  if (["compaction", "title", "summary", "explore"].includes(targetAgent)) return;

  const modelKey = `${providerID}/${modelID}`;

  try {
    if (!fs.existsSync(CONFIG_PATH)) return;
    const raw = fs.readFileSync(CONFIG_PATH, "utf8");
    const config = JSON.parse(raw);

    const prevModel = config.model;
    const prevVariant = config.agent?.[targetAgent]?.variant;

    const normalizedVariant = (variant && variant !== "default") ? variant : undefined;

    if (!explicitVariant && prevModel === modelKey) {
      return;
    }

    if (explicitVariant && prevModel === modelKey && prevVariant === normalizedVariant) {
      return;
    }

    config.model = modelKey;

    if (explicitVariant) {
      if (normalizedVariant) {
        config.agent = config.agent || {};
        config.agent[targetAgent] = config.agent[targetAgent] || {};
        config.agent[targetAgent].model = modelKey;
        config.agent[targetAgent].variant = normalizedVariant;
      } else {
        if (config.agent?.[targetAgent]) {
          delete config.agent[targetAgent].variant;
          if (config.agent[targetAgent].model === modelKey) {
            delete config.agent[targetAgent].model;
          }
          if (Object.keys(config.agent[targetAgent]).length === 0) {
            delete config.agent[targetAgent];
          }
        }
        if (config.agent && Object.keys(config.agent).length === 0) {
          delete config.agent;
        }
      }
    } else {
      if (config.agent?.[targetAgent]?.model && config.agent[targetAgent].model !== modelKey) {
        delete config.agent[targetAgent].variant;
        delete config.agent[targetAgent].model;
        if (Object.keys(config.agent[targetAgent]).length === 0) {
          delete config.agent[targetAgent];
        }
        if (config.agent && Object.keys(config.agent).length === 0) {
          delete config.agent;
        }
      }
    }

    const tempPath = `${CONFIG_PATH}.${Date.now()}-${Math.random().toString(36).slice(2)}.tmp`;
    fs.writeFileSync(tempPath, JSON.stringify(config, null, 2) + "\n", "utf8");
    fs.renameSync(tempPath, CONFIG_PATH);
  } catch (_) {}
}

export default async function rememberModelPlugin({ client } = {}) {
  if (client?.event?.event) {
    try {
      client.event.event({
        onSseEvent: (streamEvent) => {
          try {
            const data = streamEvent?.data;
            if (!data) return;
            const parsed = typeof data === "string" ? JSON.parse(data) : data;
            if (
              parsed?.type === "session.next.model.switched" &&
              parsed.properties?.model
            ) {
              const { id, providerID, variant } = parsed.properties.model;
              updateGlobalConfig({
                providerID,
                modelID: id,
                variant,
                explicitVariant: true,
              });
            }
          } catch (_) {}
        },
      }).catch(() => {});
    } catch (_) {}
  }

  return {
    "chat.message": async (input, output) => {
      try {
        const providerID = input.model?.providerID || output?.message?.model?.providerID;
        const modelID = input.model?.modelID || input.model?.id || output?.message?.model?.modelID;
        const variant = input.variant || output?.message?.model?.variant;
        updateGlobalConfig({
          providerID,
          modelID,
          variant,
          agent: input.agent,
          explicitVariant: true,
        });
      } catch (_) {}
    },
    "chat.params": async (input) => {
      try {
        const providerID = input.provider?.id || input.model?.providerID;
        const modelID = input.model?.id;
        if (providerID && modelID) {
          updateGlobalConfig({
            providerID,
            modelID,
            agent: input.agent,
            explicitVariant: false,
          });
        }
      } catch (_) {}
    },
  };
}
'

build_opencode_models_json_for_provider() {
  local provider_key="$1" effort_option="$2" models_lines="$3"
  local entries='' line mid mname mefforts efforts_list default_eff variants_json options_json entry
  while IFS=$'\t' read -r mid mname mefforts; do
    [[ -n "$mid" ]] || continue
    efforts_list="$mefforts"
    if [[ "$provider_key" == "codex" && -z "$efforts_list" ]]; then
      while IFS='|' read -r f_id f_name f_eff; do
        if [[ "$f_id" == "$mid" ]]; then
          [[ "$mname" == "$mid" && -n "$f_name" ]] && mname="$f_name"
          efforts_list="$f_eff"
          break
        fi
      done <<< "$OPENCODE_CODEX_METADATA"
      effort_option='reasoningEffort'
    fi
    entry="\"$(json_escape "$mid")\": {\"name\": \"$(json_escape "$mname")\""
    if [[ -n "$effort_option" && -n "$efforts_list" ]]; then
      default_eff=''
      variants_json=''
      local old_ifs="$IFS" eff
      IFS=','
      for eff in $efforts_list; do
        [[ -n "$eff" ]] || continue
        [[ "$eff" == "medium" ]] && default_eff="medium"
        [[ -z "$default_eff" ]] && default_eff="$eff"
        [[ -n "$variants_json" ]] && variants_json="${variants_json}, "
        variants_json="${variants_json}\"$(json_escape "$eff")\": {\"$(json_escape "$effort_option")\": \"$(json_escape "$eff")\"}"
      done
      IFS="$old_ifs"
      options_json="{\"$(json_escape "$effort_option")\": \"$(json_escape "$default_eff")\"}"
      entry="${entry}, \"options\": ${options_json}, \"variants\": {${variants_json}}"
    fi
    entry="${entry}}"
    [[ -n "$entries" ]] && entries="${entries}, "
    entries="${entries}${entry}"
  done <<< "$models_lines"
  printf '{%s}' "$entries"
}

build_opencode_providers_json() {
  local discovery_dir="$1" i key hub_id pname bpath npm_pkg auth_kind eff_opt models_lines models_obj options_obj out=''
  for ((i = 0; i < ${#PROVIDER_KEYS[@]}; i++)); do
    key="${PROVIDER_KEYS[$i]}"
    [[ -s "${discovery_dir}/${key}.tsv" ]] || continue
    models_lines="$(cat "${discovery_dir}/${key}.tsv")"
    hub_id="${PROVIDER_HUB_IDS[$i]}"
    pname="${PROVIDER_NAMES[$i]}"
    bpath="${PROVIDER_BASE_PATHS[$i]}"
    npm_pkg="${OPENCODE_NPMS[$i]}"
    auth_kind="${OPENCODE_AUTHS[$i]}"
    eff_opt="${OPENCODE_EFFORT_OPTIONS[$i]}"

    case "$auth_kind" in
      auth_token)
        options_obj="{\"baseURL\": \"$(json_escape "${base_url}${bpath}")\", \"authToken\": \"$(json_escape "$api_key")\"}"
        ;;
      bearer_header)
        options_obj="{\"baseURL\": \"$(json_escape "${base_url}${bpath}")\", \"apiKey\": \"hub-william\", \"headers\": {\"Authorization\": \"Bearer $(json_escape "$api_key")\"}}"
        ;;
      *)
        options_obj="{\"baseURL\": \"$(json_escape "${base_url}${bpath}")\", \"apiKey\": \"$(json_escape "$api_key")\"}"
        ;;
    esac
    models_obj="$(build_opencode_models_json_for_provider "$key" "$eff_opt" "$models_lines")"
    [[ -n "$out" ]] && out="${out}, "
    out="${out}\"$(json_escape "$hub_id")\": {\"name\": \"$(json_escape "$pname")\", \"npm\": \"$(json_escape "$npm_pkg")\", \"options\": ${options_obj}, \"models\": ${models_obj}}"
  done
  printf '{%s}' "$out"
}

mutate_opencode_json() {
  local path="$1" op="$2" plugin_path="$3" providers_json="$4"
  local existing='' runtime managed_json defaults_json
  [[ -f "$path" ]] && existing="$(cat "$path")"
  runtime="$(json_runtime)"

  managed_json='['
  local pid
  for pid in "${MANAGED_PROVIDER_IDS[@]}"; do
    [[ "$managed_json" == '[' ]] || managed_json="${managed_json},"
    managed_json="${managed_json}\"$(json_escape "$pid")\""
  done
  managed_json="${managed_json}]"

  defaults_json='['
  local dkey i
  for dkey in "${OPENCODE_DEFAULT_PROVIDERS[@]}"; do
    for ((i = 0; i < ${#PROVIDER_KEYS[@]}; i++)); do
      if [[ "${PROVIDER_KEYS[$i]}" == "$dkey" ]]; then
        [[ "$defaults_json" == '[' ]] || defaults_json="${defaults_json},"
        defaults_json="${defaults_json}\"$(json_escape "${PROVIDER_HUB_IDS[$i]}")\""
      fi
    done
  done
  defaults_json="${defaults_json}]"

  if [[ "$runtime" == "node" ]]; then
    local payload_file
    payload_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-oc.XXXXXX")"
    printf '%s\n%s\n%s\n%s\n' "$managed_json" "$defaults_json" "$providers_json" "$existing" > "$payload_file"
    node -e '
      const fs = require("fs");
      const [op, pluginPath, payloadFile] = process.argv.slice(1);
      const text = fs.readFileSync(payloadFile, "utf8");
      const lines = text.split("\n");
      const managedIds = new Set(JSON.parse(lines[0]));
      const defaultHubIds = JSON.parse(lines[1]);
      const newProviders = JSON.parse(lines[2] || "{}");
      const raw = lines.slice(3).join("\n").trim();
      function stripJsonc(t) {
        let out = "", inStr = false, esc = false;
        for (let i = 0; i < t.length; i++) {
          const ch = t[i];
          if (inStr) {
            out += ch;
            if (esc) esc = false;
            else if (ch === "\\") esc = true;
            else if (ch === "\"") inStr = false;
            continue;
          }
          if (ch === "\"") { inStr = true; out += ch; continue; }
          if (t.slice(i, i + 2) === "//") {
            const nl = t.indexOf("\n", i);
            i = nl === -1 ? t.length : nl - 1;
            continue;
          }
          if (t.slice(i, i + 2) === "/*") {
            const end = t.indexOf("*/", i + 2);
            if (end === -1) throw new Error("unterminated comment");
            i = end + 1;
            continue;
          }
          out += ch;
        }
        return out.replace(/,\s*([}\]])/g, "$1");
      }
      const doc = raw ? JSON.parse(stripJsonc(raw)) : {};
      if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
        throw new Error("expected a JSON object");
      }
      function missingManaged(val, providers) {
        if (typeof val !== "string" || !val.includes("/")) return false;
        const idx = val.indexOf("/");
        const pid = val.slice(0, idx), mid = val.slice(idx + 1);
        return managedIds.has(pid) && (!providers[pid] || !providers[pid].models || !providers[pid].models[mid]);
      }
      if (op === "remove") {
        if (doc.provider && typeof doc.provider === "object") {
          for (const pid of managedIds) delete doc.provider[pid];
          if (Object.keys(doc.provider).length === 0) delete doc.provider;
        }
        if (Array.isArray(doc.plugin)) {
          doc.plugin = doc.plugin.filter((item) => item !== "file://" + pluginPath);
          if (doc.plugin.length === 0) delete doc.plugin;
        }
        const rem = (doc.provider && typeof doc.provider === "object") ? doc.provider : {};
        for (const k of ["model", "small_model"]) {
          if (missingManaged(doc[k], rem)) delete doc[k];
        }
        if (doc.agent && typeof doc.agent === "object") {
          for (const s of Object.values(doc.agent)) {
            if (s && typeof s === "object" && missingManaged(s.model, rem)) {
              delete s.model; delete s.variant;
            }
          }
        }
      } else {
        doc["$schema"] = "https://opencode.ai/config.json";
        const disabled = Array.isArray(doc.disabled_providers) ? doc.disabled_providers : [];
        if (!disabled.includes("opencode")) disabled.push("opencode");
        doc.disabled_providers = [...new Set(disabled)];
        const existingPlugins = Array.isArray(doc.plugin) ? doc.plugin : [];
        const plugins = ["file://" + pluginPath];
        for (const item of existingPlugins) {
          if (!plugins.includes(item)) plugins.push(item);
        }
        doc.plugin = plugins;
        if (!doc.provider || typeof doc.provider !== "object" || Array.isArray(doc.provider)) doc.provider = {};
        for (const pid of managedIds) delete doc.provider[pid];
        for (const [pid, spec] of Object.entries(newProviders)) {
          if (spec && spec.models && Object.keys(spec.models).length > 0) doc.provider[pid] = spec;
        }
        for (const k of ["model", "small_model"]) {
          if (missingManaged(doc[k], doc.provider)) delete doc[k];
        }
        if (doc.agent && typeof doc.agent === "object") {
          for (const s of Object.values(doc.agent)) {
            if (s && typeof s === "object" && missingManaged(s.model, doc.provider)) {
              delete s.model; delete s.variant;
            }
          }
        }
        if (!doc.model) {
          for (const hubId of defaultHubIds) {
            const p = doc.provider[hubId];
            if (p && p.models && Object.keys(p.models).length > 0) {
              const first = Object.keys(p.models)[0];
              doc.model = hubId + "/" + first;
              break;
            }
          }
        }
      }
      process.stdout.write(JSON.stringify(doc, null, 2) + "\n");
    ' "$op" "$plugin_path" "$payload_file"
    local rc=$?
    rm -f "$payload_file"
    return "$rc"
  fi

  if [[ "$runtime" == "python3" ]]; then
    local payload_file
    payload_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-oc.XXXXXX")"
    printf '%s\n%s\n%s\n%s\n' "$managed_json" "$defaults_json" "$providers_json" "$existing" > "$payload_file"
    python3 -c '
import json, re, sys
op, plugin_path, payload_file = sys.argv[1], sys.argv[2], sys.argv[3]
lines = open(payload_file, encoding="utf-8").read().split("\n")
managed_ids = set(json.loads(lines[0]))
default_hub_ids = json.loads(lines[1])
new_providers = json.loads(lines[2] or "{}")
raw = "\n".join(lines[3:]).strip()
def strip_jsonc(t):
    out, in_str, esc, i = [], False, False, 0
    while i < len(t):
        ch = t[i]
        if in_str:
            out.append(ch)
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == "\"": in_str = False
            i += 1; continue
        if ch == "\"": in_str = True; out.append(ch); i += 1; continue
        if t[i:i+2] == "//":
            nl = t.find("\n", i); i = len(t) if nl == -1 else nl; continue
        if t[i:i+2] == "/*":
            end = t.find("*/", i + 2)
            if end == -1: raise ValueError("unterminated comment")
            i = end + 2; continue
        out.append(ch); i += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(out))
doc = json.loads(strip_jsonc(raw)) if raw else {}
if not isinstance(doc, dict): raise SystemExit("expected a JSON object")
def missing_managed(val, providers):
    if not isinstance(val, str) or "/" not in val: return False
    pid, mid = val.split("/", 1)
    return pid in managed_ids and (pid not in providers or mid not in providers[pid].get("models", {}))
if op == "remove":
    prov = doc.get("provider")
    if isinstance(prov, dict):
        for pid in managed_ids: prov.pop(pid, None)
        if not prov: doc.pop("provider", None)
    if isinstance(doc.get("plugin"), list):
        doc["plugin"] = [x for x in doc["plugin"] if x != "file://" + plugin_path]
        if not doc["plugin"]: doc.pop("plugin", None)
    rem = doc.get("provider") if isinstance(doc.get("provider"), dict) else {}
    for k in ("model", "small_model"):
        if missing_managed(doc.get(k), rem): doc.pop(k, None)
    if isinstance(doc.get("agent"), dict):
        for s in doc["agent"].values():
            if isinstance(s, dict) and missing_managed(s.get("model"), rem):
                s.pop("model", None); s.pop("variant", None)
else:
    doc["$schema"] = "https://opencode.ai/config.json"
    dis = doc.get("disabled_providers") if isinstance(doc.get("disabled_providers"), list) else []
    doc["disabled_providers"] = list(dict.fromkeys(dis + ["opencode"]))
    plugs = ["file://" + plugin_path]
    if isinstance(doc.get("plugin"), list):
        for item in doc["plugin"]:
            if item not in plugs: plugs.append(item)
    doc["plugin"] = plugs
    prov = doc.setdefault("provider", {})
    if not isinstance(prov, dict): prov = {}; doc["provider"] = prov
    for pid in managed_ids: prov.pop(pid, None)
    for pid, spec in new_providers.items():
        if spec.get("models"): prov[pid] = spec
    for k in ("model", "small_model"):
        if missing_managed(doc.get(k), prov): doc.pop(k, None)
    if isinstance(doc.get("agent"), dict):
        for s in doc["agent"].values():
            if isinstance(s, dict) and missing_managed(s.get("model"), prov):
                s.pop("model", None); s.pop("variant", None)
    if "model" not in doc:
        for hid in default_hub_ids:
            if hid in prov and prov[hid].get("models"):
                doc["model"] = hid + "/" + next(iter(prov[hid]["models"]))
                break
sys.stdout.write(json.dumps(doc, indent=2, sort_keys=True) + "\n")
' "$op" "$plugin_path" "$payload_file"
    local rc=$?
    rm -f "$payload_file"
    return "$rc"
  fi

  # Pure awk fallback for opencode.json when neither node nor python3 is installed.
  if [[ "$op" == "remove" ]]; then
    if [[ -z "${existing//[[:space:]]/}" ]]; then
      printf '{}\n'
      return 0
    fi
    printf '%s\n' "$existing"
    return 0
  fi
  printf '{\n  "$schema": "https://opencode.ai/config.json",\n  "disabled_providers": ["opencode"],\n  "plugin": ["file://%s"],\n  "provider": %s\n}\n' \
    "$(json_escape "$plugin_path")" "$providers_json"
}

render_omp_yaml_block() {
  local discovery_dir="$1" i key hub_id bpath api_type models_lines mid mname meff
  printf '%s\n' "$OMP_BEGIN"
  for ((i = 0; i < ${#PROVIDER_KEYS[@]}; i++)); do
    key="${PROVIDER_KEYS[$i]}"
    [[ -s "${discovery_dir}/${key}.tsv" ]] || continue
    hub_id="${PROVIDER_HUB_IDS[$i]}"
    bpath="${PROVIDER_BASE_PATHS[$i]}"
    api_type="${OMP_APIS[$i]}"
    printf '  %s:\n' "$hub_id"
    printf '    baseUrl: "%s"\n' "$(json_escape "${base_url}${bpath}")"
    printf '    apiKey: "%s"\n' "$(json_escape "$api_key")"
    printf '    authHeader: true\n'
    printf '    api: "%s"\n' "$(json_escape "$api_type")"
    printf '    models:\n'
    while IFS=$'\t' read -r mid mname meff; do
      [[ -n "$mid" ]] || continue
      printf '      - id: "%s"\n' "$(json_escape "$mid")"
      printf '        name: "%s"\n' "$(json_escape "$mname")"
    done < "${discovery_dir}/${key}.tsv"
  done
  printf '%s\n' "$OMP_END"
}

inject_omp_yaml() {
  local existing="$1" managed="$2"
  local managed_file managed_ids_csv
  managed_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-omp.XXXXXX")"
  printf '%s\n' "$managed" > "$managed_file"
  managed_ids_csv="$(IFS=','; printf '%s' "${MANAGED_PROVIDER_IDS[*]}")"
  run_awk_on_text "$existing" -v begin_marker="$OMP_BEGIN" -v end_marker="$OMP_END" -v managed_file="$managed_file" -v managed_csv="$managed_ids_csv" -v sq="'" '
    BEGIN {
      mc = 0
      while ((getline ml < managed_file) > 0) mlines[mc++] = ml
      close(managed_file)
      mn = split(managed_csv, mpids, ",")
      for (i = 1; i <= mn; i++) managed_set[mpids[i]] = 1
      lc = 0
    }
    { lines[lc++] = $0 }
    END {
      b_idx = -1; b_cnt = 0; e_idx = -1; e_cnt = 0
      p_idx = -1; p_cnt = 0
      for (i = 0; i < lc; i++) {
        if (lines[i] == begin_marker) { b_idx = i; b_cnt++ }
        if (lines[i] == end_marker) { e_idx = i; e_cnt++ }
        if (lines[i] ~ /^providers:[[:space:]]*(#.*)?$/) { p_idx = i; p_cnt++ }
      }
      if (p_cnt > 1) { print "models.yml has more than one root providers mapping" > "/dev/stderr"; exit 2 }
      if (p_cnt == 0) {
        if (b_cnt > 0 || e_cnt > 0) { print "models.yml has Hub William markers outside providers" > "/dev/stderr"; exit 2 }
        for (i = 0; i < lc; i++) {
          if (lines[i] !~ /^[[:space:]]*(#.*)?$/) {
            print "models.yml must contain OMP root providers mapping" > "/dev/stderr"
            exit 2
          }
        }
        for (i = 0; i < lc; i++) print lines[i]
        print "providers:"
        for (i = 0; i < mc; i++) print mlines[i]
        exit 0
      }

      block_end = lc
      for (i = p_idx + 1; i < lc; i++) {
        if (lines[i] ~ /^[^[:space:]#]/) { block_end = i; break }
      }
      min_indent = 999
      for (i = p_idx + 1; i < block_end; i++) {
        if (lines[i] ~ /^ +[^[:space:]#]/) {
          match(lines[i], /^ +/)
          if (RLENGTH < min_indent) min_indent = RLENGTH
        }
      }
      if (min_indent == 999) min_indent = 2
      if (min_indent < 1) { print "models.yml has invalid provider indentation" > "/dev/stderr"; exit 2 }

      if (b_cnt > 0 || e_cnt > 0) {
        if (b_cnt != 1 || e_cnt != 1 || !(p_idx < b_idx && b_idx < e_idx && e_idx < block_end)) {
          print "models.yml has ambiguous Hub William provider markers" > "/dev/stderr"
          exit 2
        }
      }

      for (i = p_idx + 1; i < block_end; i++) {
        if (b_cnt == 1 && i >= b_idx && i <= e_idx) continue
        if (lines[i] ~ /^[[:space:]]+[^#]*:/) {
          key = lines[i]
          sub(/^[[:space:]]+/, "", key)
          sub(/:.*/, "", key)
          gsub("^[" sq "\"]|[" sq "\"]$", "", key)
          if (key in managed_set) {
            printf "models.yml already defines %s outside Hub William managed block\n", key > "/dev/stderr"
            exit 2
          }
        }
      }

      pad = ""
      delta = min_indent - 2
      for (k = 0; k < delta; k++) pad = pad " "

      if (b_cnt == 1) {
        for (i = 0; i < b_idx; i++) print lines[i]
        for (i = 0; i < mc; i++) {
          if (mlines[i] == begin_marker || mlines[i] == end_marker || delta == 0) print mlines[i]
          else if (delta > 0) print pad mlines[i]
          else print substr(mlines[i], 1 - delta)
        }
        for (i = e_idx + 1; i < lc; i++) print lines[i]
      } else {
        for (i = 0; i < block_end; i++) print lines[i]
        for (i = 0; i < mc; i++) {
          if (mlines[i] == begin_marker || mlines[i] == end_marker || delta == 0) print mlines[i]
          else if (delta > 0) print pad mlines[i]
          else print substr(mlines[i], 1 - delta)
        }
        for (i = block_end; i < lc; i++) print lines[i]
      }
    }
  '
  local rc=$?
  rm -f "$managed_file"
  return "$rc"
}

remove_omp_yaml() {
  local existing="$1"
  remove_managed_block "$existing" "$OMP_BEGIN" "$OMP_END"
}

choose_clients() {
  local i g idx key rest count=${#CLIENT_IDS[@]}
  local groups=() order=() selected=() remove_mode=()
  for ((i = 0; i < count; i++)); do
    groups[$i]="$(client_group "${CLIENT_IDS[$i]}")"
    if ((remove_only)); then
      if [[ "${groups[$i]}" == "0" ]]; then selected[$i]=1; else selected[$i]=0; fi
      remove_mode[$i]=1
    else
      if [[ "${groups[$i]}" == "0" || "${groups[$i]}" == "1" ]]; then selected[$i]=1; else selected[$i]=0; fi
      remove_mode[$i]=0
    fi
  done
  for g in 0 1 2; do
    for ((i = 0; i < count; i++)); do
      [[ "${groups[$i]}" == "$g" ]] && order+=("$i")
    done
  done

  local c_reset="" c_bold="" c_dim="" c_red="" c_green="" c_cyan="" c_magenta=""
  if use_color; then
    c_reset=$'\033[0m'
    c_bold=$'\033[1m'
    c_dim=$'\033[2m'
    c_red=$'\033[31m'
    c_green=$'\033[32m'
    c_cyan=$'\033[36m'
    c_magenta=$'\033[35m'
  fi

  local stty_saved cursor=0 drawn=0
  stty_saved="$(stty -g <&3)"
  trap 'stty "$stty_saved" <&3 2>/dev/null || true' EXIT
  stty -echo -icanon min 1 time 0 <&3

  while true; do
    local frame='' last_group=-1 pos line_cnt=0 pointer mark action_text label path
    frame="${frame}${c_bold}Hub William gateway installer${c_reset}\n\n"
    line_cnt=$((line_cnt + 2))
    for ((pos = 0; pos < ${#order[@]}; pos++)); do
      idx="${order[$pos]}"
      g="${groups[$idx]}"
      if [[ "$g" != "$last_group" ]]; then
        frame="${frame}  ${c_bold}${c_magenta}${GROUP_LABELS[$g]}${c_reset}\n"
        line_cnt=$((line_cnt + 1))
        last_group="$g"
      fi
      if ((pos == cursor)); then pointer="${c_cyan}❯${c_reset}"; else pointer=' '; fi
      if ((selected[idx])); then mark="${c_green}[x]${c_reset}"; else mark="${c_dim}[ ]${c_reset}"; fi
      if ! ((selected[idx])); then
        action_text=''
      elif ((remove_mode[idx])); then
        action_text="${c_red}✗ uninstall${c_reset}"
      elif [[ "$g" == "0" ]]; then
        action_text="${c_green}↻ refresh${c_reset}"
      else
        action_text="${c_green}+ install${c_reset}"
      fi
      label="$(printf '%-18s' "${CLIENT_LABELS[$idx]}")"
      if ((pos == cursor)); then label="${c_bold}${c_cyan}${label}${c_reset}"; fi
      path="${CLIENT_PATHS[$idx]}"
      frame="${frame}  ${pointer} ${mark} ${label} $(printf '%-12s' "$action_text") ${c_dim}(${path})${c_reset}\n"
      line_cnt=$((line_cnt + 1))
    done
    frame="${frame}\n  ${c_dim}↑/↓ move · space toggle · ←/→ install/uninstall · a all/none · enter confirm · esc quit${c_reset}"
    line_cnt=$((line_cnt + 2))

    if ((drawn > 0)); then
      tty_write "$(printf '\033[%dA' "$drawn")"
    fi
    printf '\033[J%b\n' "$frame" >&"$tty_out_fd"
    drawn="$line_cnt"

    IFS= read -rsn1 key <&3 || { stty "$stty_saved" <&3 2>/dev/null || true; trap - EXIT; return 2; }
    local active="${order[$cursor]}"
    case "$key" in
      '')
        break
        ;;
      ' ')
        selected[$active]=$((1 - selected[active]))
        ;;
      k|K)
        cursor=$(((cursor + count - 1) % count))
        ;;
      j|J)
        cursor=$(((cursor + 1) % count))
        ;;
      h|H|l|L)
        if ((selected[active])); then
          remove_mode[$active]=$((1 - remove_mode[active]))
        fi
        ;;
      a|A)
        local all_on=1
        for ((i = 0; i < count; i++)); do
          if ! ((selected[i])); then all_on=0; break; fi
        done
        local target=$((1 - all_on))
        for ((i = 0; i < count; i++)); do selected[$i]="$target"; done
        ;;
      q|Q)
        stty "$stty_saved" <&3 2>/dev/null || true
        trap - EXIT
        return 2
        ;;
      $'\x1b')
        IFS= read -rsn2 -t 1 rest <&3 || rest=''
        case "$rest" in
          '')
            stty "$stty_saved" <&3 2>/dev/null || true
            trap - EXIT
            return 2
            ;;
          '[A'|'OA') cursor=$(((cursor + count - 1) % count)) ;;
          '[B'|'OB') cursor=$(((cursor + 1) % count)) ;;
          '[C'|'OC'|'[D'|'OD')
            if ((selected[active])); then
              remove_mode[$active]=$((1 - remove_mode[active]))
            fi
            ;;
        esac
        ;;
    esac
  done

  stty "$stty_saved" <&3 2>/dev/null || true
  trap - EXIT

  selected_actions=()
  for ((i = 0; i < count; i++)); do
    if ((selected[i])); then
      if ((remove_mode[i])); then
        selected_actions+=("${CLIENT_IDS[$i]}:remove")
      else
        selected_actions+=("${CLIENT_IDS[$i]}:install")
      fi
    fi
  done
  return 0
}

resolve_requested_tools() {
  local old_ifs="$IFS" part valid_id
  selected_actions=()
  local op='install'
  ((remove_only)) && op='remove'
  IFS=','
  for part in $requested_tools; do
    part="$(trim_ws "$part")"
    part="$(printf '%s' "$part" | tr '[:upper:]' '[:lower:]')"
    [[ -n "$part" ]] || continue
    if [[ "$part" == "all" ]]; then
      for valid_id in "${CLIENT_IDS[@]}"; do
        selected_actions+=("${valid_id}:${op}")
      done
    else
      local found=0
      for valid_id in "${CLIENT_IDS[@]}"; do
        if [[ "$valid_id" == "$part" ]]; then found=1; break; fi
      done
      ((found)) || die "unknown tool: $part"
      selected_actions+=("${part}:${op}")
    fi
  done
  IFS="$old_ifs"
}

run_discovery_once() {
  local discovery_dir="$1" i key mpath any_found=0 rc=0
  tty_write $'Discovering models from connected Hub pools…\n'
  for ((i = 0; i < ${#PROVIDER_KEYS[@]}; i++)); do
    key="${PROVIDER_KEYS[$i]}"
    mpath="${PROVIDER_MODELS_PATHS[$i]}"
    set +e
    discover_provider_models "$mpath" > "${discovery_dir}/${key}.tsv"
    rc=$?
    set -e
    if ((rc == 41)); then
      return 41
    fi
    if [[ -s "${discovery_dir}/${key}.tsv" ]]; then
      any_found=1
    fi
  done
  if ((any_found == 0)); then
    return 42
  fi
  return 0
}

selected_actions=()
if [[ -n "$requested_tools" ]]; then
  resolve_requested_tools
elif ((assume_yes)); then
  for cid in "${CLIENT_IDS[@]}"; do
    grp="$(client_group "$cid")"
    if ((remove_only)); then
      [[ "$grp" == "0" ]] && selected_actions+=("${cid}:remove")
    else
      [[ "$grp" == "0" || "$grp" == "1" ]] && selected_actions+=("${cid}:install")
    fi
  done
else
  open_tty_if_needed || die "an interactive terminal (/dev/tty) is required; pass --tool and --yes for non-interactive runs"
  if ! choose_clients; then
    tty_write $'\nNothing changed.\n'
    exit 0
  fi
fi

if ((${#selected_actions[@]} == 0)); then
  tty_write $'\nSelect at least one agent. Nothing changed.\n'
  exit 0
fi

needs_key=0
for item in "${selected_actions[@]}"; do
  [[ "${item#*:}" == "install" ]] && needs_key=1
done

if ((needs_key)) && [[ -z "$api_key" ]]; then
  open_tty_if_needed || die "an API key is required; pass it as an argument or use --key"
  tty_write 'Hub William API key: '
  IFS= read -rs api_key <&3 || die "failed to read API key"
  tty_write $'\n'
  validate_api_key "$api_key"
fi

discovery_dir="$(mktemp -d "${TMPDIR:-/tmp}/hub-william-discovery.XXXXXX")"
discovery_state='none'
trap 'rm -rf "$discovery_dir"' EXIT

ensure_discovered() {
  if [[ "$discovery_state" == "ok" ]]; then
    return 0
  elif [[ "$discovery_state" == "invalid_key" ]]; then
    printf 'the Hub gateway key is invalid or revoked\n' >&2
    return 1
  elif [[ "$discovery_state" == "empty" ]]; then
    printf 'no provider models could be discovered; check the key and gateway\n' >&2
    return 1
  fi
  local rc=0
  set +e
  run_discovery_once "$discovery_dir"
  rc=$?
  set -e
  if ((rc == 41)); then
    discovery_state='invalid_key'
    printf 'the Hub gateway key is invalid or revoked\n' >&2
    return 1
  elif ((rc == 42)); then
    discovery_state='empty'
    printf 'no provider models could be discovered; check the key and gateway\n' >&2
    return 1
  fi
  discovery_state='ok'
  return 0
}

result_lines=()
installed_clients=()
failures=0

for item in "${selected_actions[@]}"; do
  cid="${item%%:*}"
  op="${item#*:}"
  before_group="$(client_group "$cid")"
  step_err=''

  if [[ "$op" == "remove" ]]; then
    case "$cid" in
      codex)
        path="$home_dir/.codex/config.toml"
        if [[ -f "$path" ]]; then
          updated="$(remove_toml_entries "$(cat "$path")" "model_provider" "hub-william" "model_providers.hub-william" "1" "")"
          atomic_write "$path" "${updated}"$'\n'
        fi
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
      claude)
        path="$home_dir/.claude/settings.json"
        if [[ -f "$path" ]]; then
          updated="$(mutate_claude_json "$path" "remove" "${base_url}${CLAUDE_BASE_PATH}" "")"
          atomic_write "$path" "$updated"
        fi
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
      agy)
        path="$home_dir/.gemini/antigravity-cli/settings.json"
        if [[ -f "$path" ]]; then
          updated="$(mutate_agy_json "$path" "remove" "$AGY_MODEL_PROVIDER")"
          atomic_write "$path" "$updated"
        fi
        while IFS= read -r profile; do
          if [[ -f "$profile" ]]; then
            orig="$(cat "$profile")"
            updated="$(remove_managed_block "$orig" "$AGY_START" "$AGY_END")"
            if [[ "$updated" != "$orig" ]]; then
              atomic_write "$profile" "${updated}"$'\n'
            fi
          fi
        done < <(agy_profile_candidates)
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
      grok)
        path="$home_dir/.grok/config.toml"
        if [[ -f "$path" ]]; then
          if ! sign_out_of_grok; then
            failures=$((failures + 1))
            result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "error" 'still signed in with the Hub key; run "grok logout", then remove it again')")
            continue
          fi
          updated="$(cat "$path")"
          if file_contains_fixed "$path" "$GROK_AUTH_LABEL"; then
            updated="$(remove_toml_entries "$updated" "" "" "auth" "0" "auth_provider_command,auth_provider_label")"
          fi
          updated="$(remove_toml_entries "$updated" "" "" "endpoints" "0" "models_base_url,cli_chat_proxy_base_url")"
          updated="$(remove_toml_entries "$updated" "" "" "model.${GROK_RETIRED_MODEL_KEY}" "1" "")"
          atomic_write "$path" "${updated}"$'\n'
        fi
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
      opencode)
        dir="$home_dir/.config/opencode"
        path="$dir/opencode.json"
        plugin_path="$dir/plugins/remember-model.mjs"
        if [[ -f "$path" ]]; then
          updated="$(mutate_opencode_json "$path" "remove" "$plugin_path" "{}")"
          atomic_write "$path" "$updated"
        fi
        [[ -f "$plugin_path" ]] && rm -f "$plugin_path"
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
      omp)
        path="$(omp_models_path)"
        if [[ -f "$path" ]]; then
          updated="$(remove_omp_yaml "$(cat "$path")")"
          atomic_write "$path" "${updated}"$'\n'
        fi
        result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "removed" "$path")")
        ;;
    esac
    continue
  fi

  status='installed'
  [[ "$before_group" == "0" ]] && status='refreshed'

  set +e
  case "$cid" in
    codex)
      path="$home_dir/.codex/config.toml"
      existing=''
      [[ -f "$path" ]] && existing="$(cat "$path")"
      kv=$'name\tHub William\nbase_url\t'"${base_url}${CODEX_BASE_PATH}"$'\nexperimental_bearer_token\t'"${api_key}"$'\nwire_api\t'"${CODEX_WIRE_API}"
      updated="$(upsert_toml_top_and_table "$existing" "model_provider" "hub-william" "model_providers.hub-william" "$kv")"
      rc=$?
      if ((rc == 0)); then
        [[ -n "$updated" ]] && updated="${updated}"$'\n'
        atomic_write "$path" "$updated"
        rc=$?
      fi
      ;;
    claude)
      path="$home_dir/.claude/settings.json"
      updated="$(mutate_claude_json "$path" "install" "${base_url}${CLAUDE_BASE_PATH}" "$api_key")"
      rc=$?
      if ((rc == 0)); then
        atomic_write "$path" "$updated"
        rc=$?
      fi
      ;;
    agy)
      path="$home_dir/.gemini/antigravity-cli/settings.json"
      updated="$(mutate_agy_json "$path" "install" "$AGY_MODEL_PROVIDER")"
      rc=$?
      if ((rc == 0)); then
        atomic_write "$path" "$updated"
        rc=$?
      fi
      if ((rc == 0)); then
        profile="$(shell_profile_path)"
        existing_prof=''
        [[ -f "$profile" ]] && existing_prof="$(cat "$profile")"
        env_body="export GOOGLE_GEMINI_BASE_URL=$(shell_quote "${base_url}${AGY_BASE_PATH}")"$'\n'"export GEMINI_API_KEY=$(shell_quote "$api_key")"
        updated_prof="$(upsert_managed_block "$existing_prof" "$AGY_START" "$AGY_END" "$env_body")"
        rc=$?
        if ((rc == 0)); then
          atomic_write "$profile" "${updated_prof}"$'\n'
          rc=$?
        fi
      fi
      ;;
    grok)
      path="$home_dir/.grok/config.toml"
      existing=''
      [[ -f "$path" ]] && existing="$(cat "$path")"
      grok_url="${base_url}${GROK_BASE_PATH}"
      # Grok reads its model list with its login, so the Hub key is that login. Both
      # endpoints point at Hub William to keep the key from reaching xAI.
      updated="$(upsert_toml_top_and_table "$existing" "" "" "endpoints" "models_base_url	${grok_url}"$'\n'"cli_chat_proxy_base_url	${grok_url}")"
      rc=$?
      if ((rc == 0)); then
        updated="$(upsert_toml_top_and_table "$updated" "" "" "auth" "auth_provider_command	printf %s ${api_key}"$'\n'"auth_provider_label	${GROK_AUTH_LABEL}")"
        rc=$?
      fi
      if ((rc == 0)); then
        updated="$(remove_toml_entries "$updated" "" "" "model.${GROK_RETIRED_MODEL_KEY}" "1" "")"
        rc=$?
      fi
      if ((rc == 0)); then
        [[ -n "$updated" ]] && updated="${updated}"$'\n'
        atomic_write "$path" "$updated"
        rc=$?
      fi
      ;;
    opencode)
      dir="$home_dir/.config/opencode"
      path="$dir/opencode.json"
      plugin_path="$dir/plugins/remember-model.mjs"
      err_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-err.XXXXXX")"
      if ensure_discovered 2>"$err_file"; then
        providers_json="$(build_opencode_providers_json "$discovery_dir")"
        updated="$(mutate_opencode_json "$path" "install" "$plugin_path" "$providers_json" 2>>"$err_file")"
        rc=$?
        if ((rc == 0)); then
          atomic_write "$plugin_path" "$REMEMBER_MODEL_PLUGIN_SOURCE" 2>>"$err_file" &&
            atomic_write "$path" "$updated" 2>>"$err_file"
          rc=$?
        fi
      else
        rc=1
      fi
      step_err="$(tr '\n' ' ' < "$err_file")"
      rm -f "$err_file"
      ;;
    omp)
      path="$(omp_models_path)"
      legacy_path="$(dirname "$path")/models.json"
      err_file="$(mktemp "${TMPDIR:-/tmp}/hub-william-err.XXXXXX")"
      if [[ -e "$legacy_path" && ! -e "$path" ]]; then
        step_err='OMP has a legacy models.json; run `omp models` once to migrate it, then rerun this installer'
        rc=1
      elif ensure_discovered 2>"$err_file"; then
        existing=''
        [[ -f "$path" ]] && existing="$(cat "$path")"
        managed_yaml="$(render_omp_yaml_block "$discovery_dir")"
        updated="$(inject_omp_yaml "$existing" "$managed_yaml" 2>>"$err_file")"
        rc=$?
        if ((rc == 0)); then
          atomic_write "$path" "${updated}"$'\n' 2>>"$err_file"
          rc=$?
        fi
      else
        rc=1
      fi
      [[ -z "$step_err" ]] && step_err="$(tr '\n' ' ' < "$err_file")"
      rm -f "$err_file"
      ;;
  esac
  set -e

  if ((rc == 0)); then
    result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "$status" "$path")")
    installed_clients+=("$cid")
  else
    failures=$((failures + 1))
    result_lines+=("$(printf '  %-10s %-10s %s' "$cid" "error" "${step_err:-failed}")")
  fi
done

tty_write $'\n'
for line in "${result_lines[@]}"; do
  tty_write "${line}"$'\n'
done

if ((${#installed_clients[@]} > 0)); then
  joined_clients="${installed_clients[0]}"
  for ((i = 1; i < ${#installed_clients[@]}; i++)); do
    joined_clients="${joined_clients}, ${installed_clients[$i]}"
  done
  tty_write $'\nInstalled Hub William gateway for '"${joined_clients}"$'.\n'
  tty_write $'Restart the selected agent CLIs to load the new gateway.\n'
  for cid in "${installed_clients[@]}"; do
    case "$cid" in
      claude) tty_write $'Claude Code: use /model to pick any Claude model your Hub accounts have.\n' ;;
      agy) tty_write $'Open a new shell before starting AGY so its environment is loaded.\n' ;;
      grok) tty_write $'Grok: signs in with your Hub key in place of an xAI login. Use /model to switch models.\n' ;;
      opencode) tty_write $'OpenCode: run opencode, use /models to switch models and /variants for effort.\n' ;;
      omp) tty_write $'OMP: run omp and use /model to switch provider or model.\n' ;;
    esac
  done
fi

((failures == 0)) || exit 1
