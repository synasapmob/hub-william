#!/usr/bin/env python3
"""Install Hub William as the upstream gateway for supported agent CLIs.

    curl -fsSL https://<hub-william-origin>/tools/@default/gateway.py | python3 - --url=https://<hub-william-origin>/api
"""

import argparse
import copy
import getpass
import json
import os
import re
import select
import shlex
import shutil
import subprocess
import sys
import tempfile
import termios
import time
import tty
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


# provider-catalogue: begin (generated)
NATIVE_CLIENTS = json.loads(r'''
{
  "codex": {
    "id": "codex",
    "label": "Codex",
    "path": ".codex/config.toml",
    "base_path": "/gateway/openai/v1",
    "protocol": "OpenAI Responses",
    "wire_api": "responses"
  },
  "claude": {
    "id": "claude",
    "label": "Claude Code",
    "path": ".claude/settings.json",
    "base_path": "/gateway/claude",
    "protocol": "Anthropic Messages"
  },
  "agy": {
    "id": "agy",
    "label": "Antigravity (AGY)",
    "path": ".gemini/antigravity-cli/settings.json",
    "base_path": "/gateway/gemini",
    "protocol": "Gemini native API via Google OAuth",
    "model_provider": "gemini"
  },
  "grok": {
    "id": "grok",
    "label": "Grok",
    "path": ".grok/config.toml",
    "base_path": "/gateway/grok/v1",
    "protocol": "OpenAI-compatible chat",
    "retired_model_key": "grok-build"
  }
}
''')
OPENCODE_CATALOGUE = json.loads(r'''
{
  "codex": {
    "id": "chatgpt",
    "hub_id": "hub-codex",
    "name": "Hub William · ChatGPT",
    "base_path": "/gateway/openai/v1",
    "models_path": "/gateway/openai/v1/models",
    "owned_by": "openai",
    "npm": "@ai-sdk/openai",
    "auth": "api_key",
    "effort_option": "reasoningEffort",
    "metadata_adapter": "codex_app_server",
    "preferred_models": [
      "gpt-6-sol"
    ],
    "model_metadata": [
      {
        "id": "gpt-6-astra",
        "name": "GPT-6 Astra",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max",
          "ultra"
        ]
      },
      {
        "id": "gpt-6-sol",
        "name": "GPT-6 Sol",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max",
          "ultra"
        ]
      },
      {
        "id": "gpt-6-luna",
        "name": "GPT-6 Luna",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max"
        ]
      },
      {
        "id": "gpt-5.6-sol",
        "name": "GPT-5.6 Sol",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max",
          "ultra"
        ]
      },
      {
        "id": "gpt-5.6-terra",
        "name": "GPT-5.6 Terra",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max",
          "ultra"
        ]
      },
      {
        "id": "gpt-5.6-luna",
        "name": "GPT-5.6 Luna",
        "status": "current",
        "capabilities": [
          "chat",
          "image_input"
        ],
        "reasoning_efforts": [
          "low",
          "medium",
          "high",
          "xhigh",
          "max"
        ]
      }
    ]
  },
  "claude": {
    "id": "claude",
    "hub_id": "hub-claude",
    "name": "Hub William · Claude",
    "base_path": "/gateway/claude/v1",
    "models_path": "/gateway/claude/v1/models?limit=1000",
    "owned_by": "anthropic",
    "npm": "@ai-sdk/anthropic",
    "auth": "auth_token",
    "effort_option": "effort",
    "metadata_adapter": null,
    "preferred_models": [
      "claude-opus-5-5",
      "claude-sonnet-5-5"
    ]
  },
  "gemini": {
    "id": "gemini",
    "hub_id": "hub-gemini",
    "name": "Hub William · Gemini",
    "base_path": "/gateway/gemini/v1beta",
    "models_path": "/gateway/gemini/v1beta/models",
    "owned_by": "google",
    "npm": "@ai-sdk/google",
    "auth": "bearer_header",
    "effort_option": null,
    "metadata_adapter": null,
    "preferred_models": []
  },
  "grok": {
    "id": "grok",
    "hub_id": "hub-grok",
    "name": "Hub William · Grok",
    "base_path": "/gateway/grok/v1",
    "models_path": "/gateway/grok/v1/models",
    "owned_by": "xai",
    "npm": "@ai-sdk/openai",
    "auth": "api_key",
    "effort_option": null,
    "metadata_adapter": null,
    "preferred_models": []
  },
  "deepseek": {
    "id": "deepseek",
    "hub_id": "hub-deepseek",
    "name": "Hub William · DeepSeek",
    "base_path": "/gateway/deepseek",
    "models_path": "/gateway/deepseek/models",
    "owned_by": "deepseek",
    "npm": "@ai-sdk/openai",
    "auth": "api_key",
    "effort_option": null,
    "metadata_adapter": null,
    "preferred_models": []
  },
  "groq": {
    "id": "groq",
    "hub_id": "hub-groq",
    "name": "Hub William · Groq",
    "base_path": "/gateway/groq/v1",
    "models_path": "/gateway/groq/v1/models",
    "owned_by": "groq",
    "npm": "@ai-sdk/openai",
    "auth": "api_key",
    "effort_option": null,
    "metadata_adapter": null,
    "preferred_models": []
  }
}
''')
OMP_CATALOGUE = json.loads(r'''
{
  "codex": {
    "id": "chatgpt",
    "hub_id": "hub-codex",
    "name": "Hub William · ChatGPT",
    "base_path": "/gateway/openai/v1",
    "models_path": "/gateway/openai/v1/models",
    "owned_by": "openai",
    "api": "openai-responses"
  },
  "claude": {
    "id": "claude",
    "hub_id": "hub-claude",
    "name": "Hub William · Claude",
    "base_path": "/gateway/claude",
    "models_path": "/gateway/claude/v1/models?limit=1000",
    "owned_by": "anthropic",
    "api": "anthropic-messages"
  },
  "gemini": {
    "id": "gemini",
    "hub_id": "hub-gemini",
    "name": "Hub William · Gemini",
    "base_path": "/gateway/gemini/v1beta",
    "models_path": "/gateway/gemini/v1beta/models",
    "owned_by": "google",
    "api": "google-generative-ai"
  },
  "grok": {
    "id": "grok",
    "hub_id": "hub-grok",
    "name": "Hub William · Grok",
    "base_path": "/gateway/grok/v1",
    "models_path": "/gateway/grok/v1/models",
    "owned_by": "xai",
    "api": "openai-responses"
  },
  "deepseek": {
    "id": "deepseek",
    "hub_id": "hub-deepseek",
    "name": "Hub William · DeepSeek",
    "base_path": "/gateway/deepseek",
    "models_path": "/gateway/deepseek/models",
    "owned_by": "deepseek",
    "api": "openai-responses"
  },
  "groq": {
    "id": "groq",
    "hub_id": "hub-groq",
    "name": "Hub William · Groq",
    "base_path": "/gateway/groq/v1",
    "models_path": "/gateway/groq/v1/models",
    "owned_by": "groq",
    "api": "openai-responses"
  }
}
''')
MANAGED_PROVIDER_IDS = ('hub-codex', 'hub-claude', 'hub-gemini', 'hub-grok', 'hub-deepseek', 'hub-groq')
OPENCODE_DEFAULT_PROVIDERS = ['codex', 'claude']
# provider-catalogue: end

CLIENTS = (
    ("codex", "Codex", "~/.codex/config.toml"),
    ("claude", "Claude Code", "~/.claude/settings.json"),
    ("agy", "Antigravity (AGY)", "~/.gemini/antigravity-cli/settings.json"),
    ("grok", "Grok", "~/.grok/config.toml"),
    ("opencode", "OpenCode", "~/.config/opencode/opencode.json"),
    ("omp", "OMP", "~/.omp/agent/models.yml"),
)
AGENTS = CLIENTS
GROUP_LABELS = ("Hub William configured", "Detected", "Not detected")
OMP_BEGIN = "  # hub-william: providers begin"
OMP_END = "  # hub-william: providers end"
GROK_AUTH_LABEL = "Hub William"
AGY_START = "# >>> hub-william agy >>>"
AGY_END = "# <<< hub-william agy <<<"
ESCAPE_GRACE = 0.06

REMEMBER_MODEL_PLUGIN_SOURCE = """import fs from "node:fs";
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
    fs.writeFileSync(tempPath, JSON.stringify(config, null, 2) + "\\n", "utf8");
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
"""


def _read_key(fd):
    char = os.read(fd, 1)
    if char == b"\x1b":
        ready, _, _ = select.select([fd], [], [], ESCAPE_GRACE)
        if not ready:
            return "escape"
        prefix = os.read(fd, 1)
        if prefix not in (b"[", b"O"):
            return "other"
        return {
            b"A": "up",
            b"B": "down",
            b"C": "toggle_mode",
            b"D": "toggle_mode",
        }.get(os.read(fd, 1), "other")
    if char in (b"\r", b"\n"):
        return "enter"
    if char == b" ":
        return "space"
    if char in (b"k", b"K"):
        return "up"
    if char in (b"j", b"J"):
        return "down"
    if char in (b"h", b"H", b"l", b"L"):
        return "toggle_mode"
    if char in (b"a", b"A"):
        return "all"
    if char in (b"\x03", b"\x04"):
        return "abort"
    return "other"


def _use_color(terminal):
    if os.environ.get("NO_COLOR"):
        return False
    isatty = getattr(terminal, "isatty", None)
    return bool(callable(isatty) and isatty())


def _safe_read_text(path):
    if not os.path.isfile(path) or os.path.islink(path):
        return ""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def _strip_jsonc(text):
    output = []
    index = 0
    in_string = False
    escaped = False
    while index < len(text):
        character = text[index]
        if in_string:
            output.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            index += 1
            continue
        if character == '"':
            in_string = True
            output.append(character)
            index += 1
            continue
        if text[index : index + 2] == "//":
            end = text.find("\n", index)
            index = len(text) if end == -1 else end
            continue
        if text[index : index + 2] == "/*":
            end = text.find("*/", index + 2)
            if end == -1:
                raise ValueError("unterminated JSONC comment")
            index = end + 2
            continue
        output.append(character)
        index += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(output))


def _safe_read_json(path):
    text = _safe_read_text(path)
    if not text.strip():
        return {}
    try:
        value = json.loads(_strip_jsonc(text))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _agy_profile_candidates(home):
    candidates = [
        _shell_profile(home),
        os.path.join(home, ".zshrc"),
        os.path.join(home, ".bashrc"),
        os.path.join(home, ".profile"),
    ]
    return list(dict.fromkeys(candidates))


def _omp_models_path(home=None):
    if home is not None:
        agent_directory = os.path.join(home, ".omp", "agent")
    else:
        agent_directory = os.environ.get("PI_CODING_AGENT_DIR") or os.path.join(
            os.path.expanduser("~"), ".omp", "agent"
        )
    yaml_path = os.path.join(agent_directory, "models.yaml")
    yml_path = os.path.join(agent_directory, "models.yml")
    if os.path.exists(yml_path) or not os.path.exists(yaml_path):
        return yml_path
    return yaml_path


def _client_group(client_id, home=None):
    base = home or os.path.expanduser("~")
    if client_id == "codex":
        path = os.path.join(base, NATIVE_CLIENTS["codex"]["path"])
        if "[model_providers.hub-william]" in _safe_read_text(path):
            return 0
        if shutil.which("codex") or os.path.exists(path) or os.path.isdir(os.path.dirname(path)):
            return 1
        return 2

    if client_id == "claude":
        path = os.path.join(base, NATIVE_CLIENTS["claude"]["path"])
        document = _safe_read_json(path)
        env = document.get("env") if isinstance(document.get("env"), dict) else {}
        if "/gateway/claude" in str(env.get("ANTHROPIC_BASE_URL") or ""):
            return 0
        if shutil.which("claude") or os.path.exists(path) or os.path.isdir(os.path.dirname(path)):
            return 1
        return 2

    if client_id == "agy":
        path = os.path.join(base, NATIVE_CLIENTS["agy"]["path"])
        for profile in _agy_profile_candidates(base):
            text = _safe_read_text(profile)
            if AGY_START in text and AGY_END in text:
                return 0
        if shutil.which("agy") or os.path.exists(path) or os.path.isdir(os.path.dirname(path)):
            return 1
        return 2

    if client_id == "grok":
        path = os.path.join(base, NATIVE_CLIENTS["grok"]["path"])
        if "/gateway/grok" in _safe_read_text(path):
            return 0
        if shutil.which("grok") or os.path.exists(path) or os.path.isdir(os.path.dirname(path)):
            return 1
        return 2

    if client_id == "opencode":
        config_dir = os.path.join(base, ".config", "opencode")
        json_path = os.path.join(config_dir, "opencode.json")
        jsonc_path = os.path.join(config_dir, "opencode.jsonc")
        for candidate in (json_path, jsonc_path):
            providers = _safe_read_json(candidate).get("provider")
            if isinstance(providers, dict) and any(
                pid in providers for pid in MANAGED_PROVIDER_IDS
            ):
                return 0
        if (
            shutil.which("opencode")
            or os.path.exists(json_path)
            or os.path.exists(jsonc_path)
            or os.path.isdir(config_dir)
        ):
            return 1
        return 2

    if client_id == "omp":
        path = _omp_models_path(home)
        agent_dir = os.path.dirname(path)
        root_dir = os.path.dirname(agent_dir)
        text = _safe_read_text(path)
        if OMP_BEGIN in text or any(
            re.search(r"^\s+%s\s*:" % re.escape(pid), text, re.MULTILINE)
            for pid in MANAGED_PROVIDER_IDS
        ):
            return 0
        if (
            shutil.which("omp")
            or os.path.exists(path)
            or os.path.exists(os.path.join(agent_dir, "models.json"))
            or os.path.isdir(agent_dir)
            or os.path.isdir(root_dir)
        ):
            return 1
        return 2

    return 2


def classify_clients(home=None):
    return {client_id: _client_group(client_id, home=home) for client_id, _, _ in CLIENTS}


def choose_agents(terminal, home=None, remove_only=False):
    groups = classify_clients(home=home)
    order = []
    for target_group in (0, 1, 2):
        for index, (client_id, _label, _path) in enumerate(CLIENTS):
            if groups[client_id] == target_group:
                order.append(index)

    if remove_only:
        selected = [groups[client_id] == 0 for client_id, _, _ in CLIENTS]
    else:
        selected = [groups[client_id] in (0, 1) for client_id, _, _ in CLIENTS]
    remove_mode = [bool(remove_only)] * len(CLIENTS)
    cursor = 0
    drawn = 0
    color = _use_color(terminal)

    reset = "\033[0m" if color else ""
    bold = "\033[1m" if color else ""
    dim = "\033[2m" if color else ""
    red = "\033[31m" if color else ""
    green = "\033[32m" if color else ""
    cyan = "\033[36m" if color else ""
    magenta = "\033[35m" if color else ""

    fd = terminal.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        while True:
            lines = [
                "%sHub William gateway installer%s" % (bold, reset),
                "",
            ]
            last_group = None
            for position, index in enumerate(order):
                client_id, label, path = CLIENTS[index]
                group = groups[client_id]
                if group != last_group:
                    lines.append("  %s%s%s%s" % (bold, magenta, GROUP_LABELS[group], reset))
                    last_group = group
                is_cursor = position == cursor
                pointer = "%s❯%s" % (cyan, reset) if is_cursor else " "
                mark = "%s[x]%s" % (green, reset) if selected[index] else "%s[ ]%s" % (dim, reset)
                if not selected[index]:
                    action_text = ""
                elif remove_mode[index]:
                    action_text = "%s✗ uninstall%s" % (red, reset)
                elif group == 0:
                    action_text = "%s↻ refresh%s" % (green, reset)
                else:
                    action_text = "%s+ install%s" % (green, reset)
                padded_label = "%-18s" % label
                if is_cursor:
                    padded_label = "%s%s%s%s" % (bold, cyan, padded_label, reset)
                lines.append(
                    "  %s %s %s %-12s %s(%s)%s"
                    % (pointer, mark, padded_label, action_text, dim, path, reset)
                )
            lines.extend(
                [
                    "",
                    "  %s↑/↓ move · space toggle · ←/→ install/uninstall · a all/none · enter confirm · esc quit%s"
                    % (dim, reset),
                ]
            )
            if drawn:
                terminal.write("\033[%dA" % drawn)
            terminal.write("\033[J" + "\n".join(lines) + "\n")
            terminal.flush()
            drawn = len(lines)

            key = _read_key(fd)
            active_index = order[cursor]
            if key == "up":
                cursor = (cursor - 1) % len(order)
            elif key == "down":
                cursor = (cursor + 1) % len(order)
            elif key == "space":
                selected[active_index] = not selected[active_index]
            elif key == "toggle_mode":
                if selected[active_index]:
                    remove_mode[active_index] = not remove_mode[active_index]
            elif key == "all":
                target = not all(selected)
                selected = [target] * len(CLIENTS)
            elif key == "enter":
                chosen = [
                    (CLIENTS[index][0], "remove" if remove_mode[index] else "install")
                    for index, enabled in enumerate(selected)
                    if enabled
                ]
                if any(action == "remove" for _, action in chosen):
                    return chosen
                return [client_id for client_id, _ in chosen]
            elif key == "escape":
                return None
            elif key == "abort":
                raise KeyboardInterrupt
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def _toml_string(value):
    return json.dumps(value, ensure_ascii=True)


def _upsert_top_level(text, values):
    lines = text.splitlines(True)
    table_start = next(
        (index for index, line in enumerate(lines) if line.lstrip().startswith("[")),
        len(lines),
    )
    for key, value in values.items():
        pattern = re.compile(r"^\s*%s\s*=" % re.escape(key))
        replacement = "%s = %s\n" % (key, _toml_string(value))
        found = next(
            (index for index in range(table_start) if pattern.match(lines[index])),
            None,
        )
        if found is None:
            lines.insert(table_start, replacement)
            table_start += 1
        else:
            lines[found] = replacement
    return "".join(lines)


def _remove_top_level(text, key, expected_value):
    lines = text.splitlines(True)
    table_start = next(
        (index for index, line in enumerate(lines) if line.lstrip().startswith("[")),
        len(lines),
    )
    pattern = re.compile(
        r"^\s*%s\s*=\s*%s\s*(?:#.*)?$" % (re.escape(key), re.escape(_toml_string(expected_value)))
    )
    return "".join(
        line
        for index, line in enumerate(lines)
        if index >= table_start or not pattern.match(line)
    )


def _upsert_toml_table(text, table, values):
    lines = text.splitlines(True)
    header = "[%s]" % table
    start = next(
        (index for index, line in enumerate(lines) if line.strip() == header),
        None,
    )
    if start is None:
        if text and not text.endswith("\n"):
            lines.append("\n")
        if lines and lines[-1].strip():
            lines.append("\n")
        lines.append(header + "\n")
        start = len(lines) - 1
        end = len(lines)
    else:
        end = next(
            (
                index
                for index in range(start + 1, len(lines))
                if lines[index].lstrip().startswith("[")
            ),
            len(lines),
        )
    for key, value in values.items():
        pattern = re.compile(r"^\s*%s\s*=" % re.escape(key))
        replacement = "%s = %s\n" % (key, _toml_string(value))
        found = next(
            (index for index in range(start + 1, end) if pattern.match(lines[index])),
            None,
        )
        if found is None:
            lines.insert(end, replacement)
            end += 1
        else:
            lines[found] = replacement
    return "".join(lines)


def _remove_toml_table(text, table):
    lines = text.splitlines(True)
    header = "[%s]" % table
    start = next(
        (index for index, line in enumerate(lines) if line.strip() == header),
        None,
    )
    if start is None:
        return text
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index].lstrip().startswith("[")
        ),
        len(lines),
    )
    while start > 0 and not lines[start - 1].strip():
        start -= 1
    return "".join(lines[:start] + lines[end:])


def _remove_toml_keys(text, table, keys):
    lines = text.splitlines(True)
    header = "[%s]" % table
    start = next(
        (index for index, line in enumerate(lines) if line.strip() == header),
        None,
    )
    if start is None:
        return text
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index].lstrip().startswith("[")
        ),
        len(lines),
    )
    patterns = [re.compile(r"^\s*%s\s*=" % re.escape(key)) for key in keys]
    kept_body = [
        line
        for line in lines[start + 1 : end]
        if not any(pattern.match(line) for pattern in patterns)
    ]
    meaningful = [
        line for line in kept_body if line.strip() and not line.lstrip().startswith("#")
    ]
    if not meaningful:
        return _remove_toml_table(text, table)
    return "".join(lines[: start + 1] + kept_body + lines[end:])


def _read_text(path):
    if not os.path.exists(path):
        return ""
    if os.path.islink(path):
        raise ValueError("refusing to replace symlink: %s" % path)
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _read_json(path):
    text = _read_text(path)
    if not text.strip():
        return {}
    try:
        value = json.loads(_strip_jsonc(text))
    except ValueError as error:
        raise ValueError("cannot update %s: %s" % (path, error))
    if not isinstance(value, dict):
        raise ValueError("cannot update %s: expected a JSON object" % path)
    return value


def _upsert_managed_block(text, start, end, body):
    start_index = text.find(start)
    end_index = text.find(end)
    block = "%s\n%s\n%s\n" % (start, body.rstrip("\n"), end)
    if start_index < 0 and end_index < 0:
        separator = "" if not text or text.endswith("\n\n") else "\n"
        return text + separator + block
    if start_index < 0 or end_index < start_index:
        raise ValueError("cannot update malformed Hub William managed block")
    end_index += len(end)
    if end_index < len(text) and text[end_index] == "\n":
        end_index += 1
    return text[:start_index] + block + text[end_index:]


def _remove_managed_block(text, start, end):
    start_index = text.find(start)
    end_index = text.find(end)
    if start_index < 0 and end_index < 0:
        return text
    if start_index < 0 or end_index < start_index:
        raise ValueError("cannot remove malformed Hub William managed block")
    end_index += len(end)
    if end_index < len(text) and text[end_index] == "\n":
        end_index += 1
    prefix = text[:start_index]
    suffix = text[end_index:]
    if prefix.endswith("\n\n") and suffix:
        prefix = prefix[:-1]
    return prefix + suffix


def _shell_profile(home):
    shell = os.path.basename(os.environ.get("SHELL", ""))
    filename = {"bash": ".bashrc", "zsh": ".zshrc"}.get(shell, ".profile")
    return os.path.join(home, filename)


def build_changes(home, key, gateway_url, agents):
    changes = {}
    if "codex" in agents:
        path = os.path.join(home, NATIVE_CLIENTS["codex"]["path"])
        text = _upsert_top_level(_read_text(path), {"model_provider": "hub-william"})
        changes[path] = _upsert_toml_table(
            text,
            "model_providers.hub-william",
            {
                "name": "Hub William",
                "base_url": gateway_url + NATIVE_CLIENTS["codex"]["base_path"],
                "experimental_bearer_token": key,
                "wire_api": NATIVE_CLIENTS["codex"]["wire_api"],
            },
        )
    if "claude" in agents:
        path = os.path.join(home, NATIVE_CLIENTS["claude"]["path"])
        document = _read_json(path)
        environment = document.setdefault("env", {})
        if not isinstance(environment, dict):
            raise ValueError("cannot update %s: env must be a JSON object" % path)
        environment["ANTHROPIC_BASE_URL"] = gateway_url + NATIVE_CLIENTS["claude"]["base_path"]
        environment["ANTHROPIC_AUTH_TOKEN"] = key
        environment["CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY"] = "1"
        changes[path] = json.dumps(document, indent=2, sort_keys=True) + "\n"
    if "agy" in agents:
        path = os.path.join(home, NATIVE_CLIENTS["agy"]["path"])
        document = _read_json(path)
        document["modelProvider"] = NATIVE_CLIENTS["agy"]["model_provider"]
        changes[path] = json.dumps(document, indent=2, sort_keys=True) + "\n"

        profile = _shell_profile(home)
        environment = "\n".join(
            [
                "export GOOGLE_GEMINI_BASE_URL=%s"
                % shlex.quote(gateway_url + NATIVE_CLIENTS["agy"]["base_path"]),
                "export GEMINI_API_KEY=%s" % shlex.quote(key),
            ]
        )
        changes[profile] = _upsert_managed_block(
            _read_text(profile),
            AGY_START,
            AGY_END,
            environment,
        )
    if "grok" in agents:
        path = os.path.join(home, NATIVE_CLIENTS["grok"]["path"])
        text = _read_text(path)
        base_url = gateway_url + NATIVE_CLIENTS["grok"]["base_path"]
        # Grok reads its model list with its login, so the Hub key is that login. Both
        # endpoints point at Hub William to keep the key from reaching xAI.
        text = _upsert_toml_table(
            text,
            "endpoints",
            {"models_base_url": base_url, "cli_chat_proxy_base_url": base_url},
        )
        text = _upsert_toml_table(
            text,
            "auth",
            {
                "auth_provider_command": "printf %s " + shlex.quote(key),
                "auth_provider_label": GROK_AUTH_LABEL,
            },
        )
        changes[path] = _remove_toml_table(
            text, "model." + NATIVE_CLIENTS["grok"]["retired_model_key"]
        )
    return changes


def _sign_out_of_grok(home):
    """Drop the Hub key Grok keeps as its login.

    Without the Hub endpoints Grok would send that key to xAI, so the login goes
    before they do.
    """
    folder = os.path.join(home, ".grok")
    auth = os.path.join(folder, "auth.json")

    def signed_in():
        return '"external"' in _safe_read_text(auth)

    if GROK_AUTH_LABEL not in _safe_read_text(os.path.join(folder, "config.toml")):
        return
    if not signed_in():
        return
    command = shutil.which("grok") or os.path.join(folder, "bin", "grok")
    try:
        subprocess.run(
            [command, "logout"],
            env=dict(os.environ, HOME=home),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass
    if signed_in():
        raise ValueError(
            'Grok is still signed in with the Hub key. Run "grok logout", then remove it again.'
        )


def build_removal_changes(home, agent_id):
    changes = {}
    if agent_id == "codex":
        path = os.path.join(home, NATIVE_CLIENTS["codex"]["path"])
        if os.path.exists(path):
            text = _remove_top_level(_read_text(path), "model_provider", "hub-william")
            text = _remove_toml_table(text, "model_providers.hub-william")
            changes[path] = text
    elif agent_id == "claude":
        path = os.path.join(home, NATIVE_CLIENTS["claude"]["path"])
        if os.path.exists(path):
            document = _read_json(path)
            environment = document.get("env")
            if isinstance(environment, dict):
                if "/gateway/claude" in str(environment.get("ANTHROPIC_BASE_URL") or ""):
                    environment.pop("ANTHROPIC_BASE_URL", None)
                    environment.pop("ANTHROPIC_AUTH_TOKEN", None)
                    environment.pop("CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY", None)
                if not environment:
                    document.pop("env", None)
            changes[path] = json.dumps(document, indent=2, sort_keys=True) + "\n"
    elif agent_id == "agy":
        path = os.path.join(home, NATIVE_CLIENTS["agy"]["path"])
        if os.path.exists(path):
            document = _read_json(path)
            if document.get("modelProvider") == NATIVE_CLIENTS["agy"]["model_provider"]:
                document.pop("modelProvider", None)
            changes[path] = json.dumps(document, indent=2, sort_keys=True) + "\n"
        for profile in _agy_profile_candidates(home):
            if os.path.exists(profile):
                original = _read_text(profile)
                updated = _remove_managed_block(original, AGY_START, AGY_END)
                if updated != original:
                    changes[profile] = updated
    elif agent_id == "grok":
        path = os.path.join(home, NATIVE_CLIENTS["grok"]["path"])
        if os.path.exists(path):
            text = _read_text(path)
            if GROK_AUTH_LABEL in text:
                text = _remove_toml_keys(
                    text, "auth", ("auth_provider_command", "auth_provider_label")
                )
            text = _remove_toml_keys(
                text, "endpoints", ("models_base_url", "cli_chat_proxy_base_url")
            )
            text = _remove_toml_table(
                text, "model." + NATIVE_CLIENTS["grok"]["retired_model_key"]
            )
            changes[path] = text
    return changes


def _gateway_models(gateway_url, key, spec):
    request = Request(
        gateway_url + spec["models_path"],
        headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.load(response)
    except HTTPError as error:
        try:
            payload = json.load(error)
        except (OSError, ValueError):
            payload = {}
        finally:
            error.close()
        if (
            error.code == 401
            and isinstance(payload, dict)
            and payload.get("code") == "invalid_gateway_key"
        ):
            raise ValueError("the Hub gateway key is invalid or revoked")
        return []
    except (URLError, TimeoutError, ValueError):
        return []
    models = payload.get("data", []) if isinstance(payload, dict) else []
    return [model for model in models if isinstance(model, dict) and model.get("id")]


def _discover_catalogues(gateway_url, key):
    specs = OPENCODE_CATALOGUE or OMP_CATALOGUE
    return {
        provider: _gateway_models(gateway_url, key, spec)
        for provider, spec in specs.items()
    }


def _read_rpc_response(process, request_id, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        remaining = max(0, deadline - time.monotonic())
        ready, _, _ = select.select([process.stdout], [], [], remaining)
        if not ready:
            break
        line = process.stdout.readline()
        if not line:
            break
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if message.get("id") == request_id:
            return message
    return None


def _send_rpc(process, message):
    process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
    process.stdin.flush()


def _codex_models():
    if not shutil.which("codex"):
        return []
    process = None
    try:
        process = subprocess.Popen(
            ["codex", "app-server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        _send_rpc(
            process,
            {
                "method": "initialize",
                "id": 1,
                "params": {
                    "clientInfo": {"name": "hub-william-opencode", "version": "1"},
                    "capabilities": None,
                },
            },
        )
        if not _read_rpc_response(process, 1):
            return []
        _send_rpc(process, {"method": "initialized"})
        _send_rpc(
            process,
            {
                "method": "model/list",
                "id": 2,
                "params": {"includeHidden": False, "limit": 100},
            },
        )
        response = _read_rpc_response(process, 2)
        data = (response or {}).get("result", {}).get("data", [])
        return [model for model in data if isinstance(model, dict) and model.get("model")]
    except (OSError, ValueError, AttributeError):
        return []
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()


def _codex_model_config(available, discovered, metadata=None):
    local = {model["model"]: model for model in discovered}
    if metadata is None:
        metadata = next(
            (
                spec.get("model_metadata", [])
                for spec in OPENCODE_CATALOGUE.values()
                if spec["id"] == "chatgpt"
            ),
            [],
        )
    fallback = {
        model["id"]: (model["name"], model.get("reasoning_efforts", []))
        for model in metadata
    }
    models = {}
    for model in available:
        identifier = model["id"]
        if identifier in models:
            continue
        local_model = local.get(identifier, {})
        efforts = [
            item.get("reasoningEffort")
            for item in local_model.get("supportedReasoningEfforts", [])
            if isinstance(item, dict) and item.get("reasoningEffort")
        ]
        if not efforts and identifier in fallback:
            efforts = fallback[identifier][1]
        entry = {
            "name": local_model.get("displayName")
            or model.get("display_name")
            or model.get("name")
            or fallback.get(identifier, (identifier,))[0],
        }
        if efforts:
            entry["options"] = {
                "reasoningEffort": "medium" if "medium" in efforts else efforts[0]
            }
            entry["variants"] = {effort: {"reasoningEffort": effort} for effort in efforts}
        models[identifier] = entry
    return models


def _provider_model_config(models, effort_option=None):
    configured = {}
    for model in models:
        identifier = model["id"]
        entry = {"name": model.get("display_name") or model.get("name") or identifier}
        effort_capability = (model.get("capabilities") or {}).get("effort") or {}
        efforts = [
            name
            for name, support in effort_capability.items()
            if name != "supported"
            and isinstance(support, dict)
            and support.get("supported")
        ]
        if effort_option and efforts:
            default = "medium" if "medium" in efforts else efforts[0]
            entry["options"] = {effort_option: default}
            entry["variants"] = {
                effort: {effort_option: effort} for effort in efforts
            }
        configured[identifier] = entry
    return configured


def _missing_managed_model(value, managed_ids, providers):
    if not isinstance(value, str) or "/" not in value:
        return False
    provider_id, model_id = value.split("/", 1)
    return provider_id in managed_ids and (
        provider_id not in providers or model_id not in providers[provider_id]["models"]
    )


def build_opencode_config(existing, gateway_url, key, catalogues, plugin_path=None):
    document = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    document["$schema"] = "https://opencode.ai/config.json"
    disabled = document.get("disabled_providers")
    if not isinstance(disabled, list):
        disabled = []
    document["disabled_providers"] = list(dict.fromkeys(disabled + ["opencode"]))
    providers = document.get("provider")
    if not isinstance(providers, dict):
        providers = {}
    document["provider"] = providers

    plugins = []
    if plugin_path:
        plugins.append("file://" + plugin_path)
    if isinstance(existing, dict) and isinstance(existing.get("plugin"), list):
        for item in existing["plugin"]:
            if item not in plugins:
                plugins.append(item)
    if plugins:
        document["plugin"] = plugins

    provider_specs = {}
    for provider_key, spec in OPENCODE_CATALOGUE.items():
        options = {"baseURL": gateway_url + spec["base_path"]}
        if spec["auth"] == "auth_token":
            options["authToken"] = key
        elif spec["auth"] == "bearer_header":
            options["apiKey"] = "hub-william"
            options["headers"] = {"Authorization": "Bearer " + key}
        else:
            options["apiKey"] = key
        available = catalogues.get(provider_key, [])
        models = (
            _codex_model_config(
                available,
                catalogues.get("codex_metadata", []),
                spec.get("model_metadata", []),
            )
            if spec["metadata_adapter"] == "codex_app_server"
            else _provider_model_config(available, effort_option=spec["effort_option"])
        )
        provider_specs[spec["hub_id"]] = {
            "name": spec["name"],
            "npm": spec["npm"],
            "options": options,
            "models": models,
        }
    managed_ids = set(MANAGED_PROVIDER_IDS) | provider_specs.keys()
    for provider_id in managed_ids:
        providers.pop(provider_id, None)
    for provider_id, provider in provider_specs.items():
        if provider["models"]:
            providers[provider_id] = provider
    for model_key in ("model", "small_model"):
        if _missing_managed_model(document.get(model_key), managed_ids, providers):
            document.pop(model_key, None)
    if isinstance(document.get("agent"), dict):
        for settings in document["agent"].values():
            if isinstance(settings, dict) and _missing_managed_model(
                settings.get("model"), managed_ids, providers
            ):
                settings.pop("model", None)
                settings.pop("variant", None)
    if "model" not in document:
        for provider_key in OPENCODE_DEFAULT_PROVIDERS:
            spec = OPENCODE_CATALOGUE[provider_key]
            installed = providers.get(spec["hub_id"])
            if not installed:
                continue
            preferred = next(
                (mid for mid in spec["preferred_models"] if mid in installed["models"]),
                next(iter(installed["models"])),
            )
            document["model"] = spec["hub_id"] + "/" + preferred
            break
    return document


def remove_opencode_config(existing, plugin_path=None):
    document = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    managed_ids = set(MANAGED_PROVIDER_IDS)
    providers = document.get("provider")
    if isinstance(providers, dict):
        for provider_id in managed_ids:
            providers.pop(provider_id, None)
        if not providers:
            document.pop("provider", None)
    if plugin_path and isinstance(document.get("plugin"), list):
        target = "file://" + plugin_path
        document["plugin"] = [item for item in document["plugin"] if item != target]
        if not document["plugin"]:
            document.pop("plugin", None)
    remaining_providers = document.get("provider") if isinstance(document.get("provider"), dict) else {}
    for model_key in ("model", "small_model"):
        if _missing_managed_model(document.get(model_key), managed_ids, remaining_providers):
            document.pop(model_key, None)
    if isinstance(document.get("agent"), dict):
        for settings in document["agent"].values():
            if isinstance(settings, dict) and _missing_managed_model(
                settings.get("model"), managed_ids, remaining_providers
            ):
                settings.pop("model", None)
                settings.pop("variant", None)
    return document


def _yaml_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def _omp_model_lines(models):
    output = []
    seen = set()
    for model in models:
        identifier = str(model.get("id") or "").strip()
        if not identifier or identifier in seen:
            continue
        seen.add(identifier)
        name = model.get("display_name") or model.get("name") or identifier
        output.extend(
            [
                "      - id: %s\n" % _yaml_string(identifier),
                "        name: %s\n" % _yaml_string(name),
            ]
        )
    return output


def _render_omp_provider(provider_id, base_url, api, key, models):
    lines = [
        "  %s:\n" % provider_id,
        "    baseUrl: %s\n" % _yaml_string(base_url),
        "    apiKey: %s\n" % _yaml_string(key),
        "    authHeader: true\n",
        "    api: %s\n" % _yaml_string(api),
        "    models:\n",
    ]
    lines.extend(_omp_model_lines(models))
    return lines


def _render_omp_managed_providers(gateway_url, key, catalogues):
    specs = (
        (
            spec["hub_id"],
            gateway_url + spec["base_path"],
            spec["api"],
            catalogues.get(provider, []),
        )
        for provider, spec in OMP_CATALOGUE.items()
    )
    lines = [OMP_BEGIN + "\n"]
    installed = []
    for provider_id, base_url, api, models in specs:
        if not models:
            continue
        installed.append(provider_id)
        lines.extend(_render_omp_provider(provider_id, base_url, api, key, models))
    lines.append(OMP_END + "\n")
    return "".join(lines), installed


def _inject_omp_managed_providers(text, managed):
    lines = text.splitlines(True)
    begin = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == OMP_BEGIN]
    end = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == OMP_END]
    providers = [
        index
        for index, line in enumerate(lines)
        if re.match(r"^providers:\s*(?:#.*)?(?:\r?\n)?$", line)
    ]
    if len(providers) > 1:
        raise ValueError("models.yml has more than one root providers mapping")
    if not providers:
        if begin or end:
            raise ValueError("models.yml has Hub William markers outside providers")
        meaningful = [
            line
            for line in lines
            if line.strip() and not line.lstrip().startswith("#")
        ]
        if meaningful:
            raise ValueError("models.yml must contain OMP's root `providers:` mapping")
        prefix = text
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        return prefix + "providers:\n" + managed

    provider_line = providers[0]
    block_end = len(lines)
    for index in range(provider_line + 1, len(lines)):
        line = lines[index]
        if line.strip() and not line[0].isspace() and not line.lstrip().startswith("#"):
            block_end = index
            break
    indentation = [
        len(line) - len(line.lstrip(" "))
        for line in lines[provider_line + 1 : block_end]
        if line.strip() and not line.lstrip().startswith("#") and line[0] == " "
    ]
    provider_indent = min(indentation) if indentation else 2
    if provider_indent < 1:
        raise ValueError("models.yml has invalid provider indentation")
    delta = provider_indent - 2
    managed_lines = []
    for line in managed.splitlines(True):
        if line.rstrip("\r\n") in (OMP_BEGIN, OMP_END):
            managed_lines.append(line)
        elif delta >= 0:
            managed_lines.append(" " * delta + line)
        else:
            managed_lines.append(line[-delta:])
    if begin or end:
        if (
            len(begin) != 1
            or len(end) != 1
            or not provider_line < begin[0] < end[0] < block_end
        ):
            raise ValueError("models.yml has ambiguous Hub William provider markers")
        unmanaged = lines[provider_line + 1 : begin[0]] + lines[end[0] + 1 : block_end]
    else:
        unmanaged = lines[provider_line + 1 : block_end]
    for line in unmanaged:
        if not line[:1].isspace() or line.lstrip().startswith("#") or ":" not in line:
            continue
        provider_id = line.strip().split(":", 1)[0].strip("'\"")
        if provider_id in MANAGED_PROVIDER_IDS:
            raise ValueError(
                "models.yml already defines %s outside Hub William's managed block"
                % provider_id
            )
    if begin:
        return "".join(lines[: begin[0]] + managed_lines + lines[end[0] + 1 :])
    before = "".join(lines[:block_end])
    if before and not before.endswith("\n"):
        before += "\n"
    if before and before.splitlines()[-1].strip():
        before += "\n"
    return before + "".join(managed_lines) + "".join(lines[block_end:])


def build_omp_document(existing, gateway_url, key, catalogues):
    managed, installed = _render_omp_managed_providers(gateway_url, key, catalogues)
    if not installed:
        raise ValueError("the key has no reachable provider pools")
    return _inject_omp_managed_providers(existing, managed), installed


def remove_omp_document(existing):
    lines = existing.splitlines(True)
    begin = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == OMP_BEGIN]
    end = [index for index, line in enumerate(lines) if line.rstrip("\r\n") == OMP_END]
    if not begin and not end:
        return existing
    if len(begin) != 1 or len(end) != 1 or end[0] < begin[0]:
        raise ValueError("models.yml has ambiguous Hub William provider markers")
    return "".join(lines[: begin[0]] + lines[end[0] + 1 :])


def _read_omp_document(path):
    if not os.path.exists(path):
        legacy = os.path.join(os.path.dirname(path), "models.json")
        if os.path.exists(legacy):
            raise ValueError(
                "OMP has a legacy models.json; run `omp models` once to migrate it, then rerun this installer"
            )
        return ""
    return _read_text(path)


def _atomic_write(path, text):
    directory = os.path.dirname(path)
    if not os.path.isdir(directory):
        os.makedirs(directory, mode=0o700)
    if os.path.isfile(path):
        backup = path + ".hub-william.bak"
        if not os.path.exists(backup):
            shutil.copy2(path, backup)
            os.chmod(backup, 0o600)
    fd, temporary = tempfile.mkstemp(prefix=".hub-william-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _validated_gateway_url(value):
    value = (value or "").strip().rstrip("/")
    parsed = urlparse(value)
    local_http = parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1")
    if parsed.scheme != "https" and not local_http:
        raise ValueError("gateway URL must use HTTPS (or localhost HTTP)")
    if not parsed.netloc:
        raise ValueError("gateway URL is not a valid origin")
    return value


def _validated_key(value):
    value = (value or "").strip()
    if len(value) < 8 or any(character.isspace() for character in value):
        raise ValueError("the Hub William API key is invalid")
    return value


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Point Codex, Claude Code, Antigravity, Grok, OpenCode, and OMP at a Hub William gateway key.",
    )
    parser.add_argument(
        "--key",
        metavar="KEY",
        help="gateway API key; omit to type it hidden after choosing clients",
    )
    parser.add_argument(
        "--url",
        metavar="ORIGIN",
        help="gateway origin; defaults to HUB_WILLIAM_GATEWAY_URL",
    )
    parser.add_argument(
        "--tool",
        action="append",
        metavar="TOOL",
        help="client ID (codex, claude, agy, grok, opencode, omp, or all); skips picker",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="skip the interactive picker and apply to configured/detected clients",
    )
    parser.add_argument(
        "--remove",
        action="store_true",
        help="remove managed Hub William configuration from selected clients",
    )
    return parser.parse_args(argv)


def _resolve_requested_tools(tool_args):
    valid = {client_id for client_id, _, _ in CLIENTS}
    requested = []
    for raw in tool_args or []:
        for part in raw.split(","):
            name = part.strip().lower()
            if not name:
                continue
            if name == "all":
                for client_id, _, _ in CLIENTS:
                    if client_id not in requested:
                        requested.append(client_id)
            elif name in valid:
                if name not in requested:
                    requested.append(name)
            else:
                raise ValueError("unknown tool: %s" % name)
    return requested


def _normalize_actions(selection):
    if selection is None:
        return None
    actions = []
    for item in selection:
        if isinstance(item, tuple):
            actions.append(item)
        else:
            actions.append((item, "install"))
    return actions


def install(terminal, args, home=None):
    gateway_url = _validated_gateway_url(
        args.url or os.environ.get("HUB_WILLIAM_GATEWAY_URL")
    )
    key = _validated_key(args.key) if args.key is not None else None
    remove_only = bool(getattr(args, "remove", False))
    tool_args = getattr(args, "tool", None)
    assume_yes = bool(getattr(args, "yes", False))

    if tool_args:
        targets = _resolve_requested_tools(tool_args)
        actions = [(client_id, "remove" if remove_only else "install") for client_id in targets]
    elif assume_yes:
        groups = classify_clients(home=home)
        target_groups = (0,) if remove_only else (0, 1)
        actions = [
            (client_id, "remove" if remove_only else "install")
            for client_id, _, _ in CLIENTS
            if groups[client_id] in target_groups
        ]
    else:
        if home is None and not remove_only:
            selection = choose_agents(terminal)
        else:
            selection = choose_agents(terminal, home=home, remove_only=remove_only)
        actions = _normalize_actions(selection)

    if actions is None:
        terminal.write("\nNothing changed.\n")
        terminal.flush()
        return 0
    if not actions:
        terminal.write("\nSelect at least one agent. Nothing changed.\n")
        terminal.flush()
        return 0

    needs_key = any(action == "install" for _, action in actions)
    if needs_key and key is None:
        key = _validated_key(
            getpass.getpass("Hub William API key: ", stream=terminal)
        )

    base_home = home or os.path.expanduser("~")
    groups_before = classify_clients(home=home)
    shared_catalogues = None
    discovery_error = None

    def get_catalogues():
        nonlocal shared_catalogues, discovery_error
        if shared_catalogues is not None:
            return shared_catalogues
        if discovery_error is not None:
            raise discovery_error
        terminal.write("Discovering models from connected Hub pools…\n")
        terminal.flush()
        try:
            discovered = _discover_catalogues(gateway_url, key)
        except ValueError as error:
            discovery_error = error
            raise
        if not any(discovered.values()):
            error = ValueError("no provider models could be discovered; check the key and gateway")
            discovery_error = error
            raise error
        shared_catalogues = discovered
        return shared_catalogues

    results = []
    installed_clients = []
    failures = 0

    for client_id, action in actions:
        try:
            if action == "remove":
                if client_id == "opencode":
                    config_dir = os.path.join(base_home, ".config", "opencode")
                    path = os.path.join(config_dir, "opencode.json")
                    plugin_path = os.path.join(config_dir, "plugins", "remember-model.mjs")
                    if os.path.exists(path):
                        document = remove_opencode_config(_read_json(path), plugin_path=plugin_path)
                        _atomic_write(path, json.dumps(document, indent=2, sort_keys=True) + "\n")
                    if os.path.isfile(plugin_path):
                        os.unlink(plugin_path)
                    results.append((client_id, "removed", path))
                elif client_id == "omp":
                    path = _omp_models_path(home)
                    if os.path.exists(path):
                        updated = remove_omp_document(_read_omp_document(path))
                        _atomic_write(path, updated)
                    results.append((client_id, "removed", path))
                else:
                    if client_id == "grok":
                        _sign_out_of_grok(base_home)
                    changes = build_removal_changes(base_home, client_id)
                    for path, text in changes.items():
                        _atomic_write(path, text)
                    results.append((client_id, "removed", ", ".join(changes) or "not configured"))
                continue

            status = "refreshed" if groups_before.get(client_id) == 0 else "installed"
            if client_id == "opencode":
                catalogues = get_catalogues()
                local_catalogues = dict(catalogues)
                local_catalogues["codex_metadata"] = (
                    _codex_models()
                    if any(
                        catalogues.get(provider)
                        for provider, spec in OPENCODE_CATALOGUE.items()
                        if spec.get("metadata_adapter") == "codex_app_server"
                    )
                    else []
                )
                config_dir = os.path.join(base_home, ".config", "opencode")
                path = os.path.join(config_dir, "opencode.json")
                plugin_path = os.path.join(config_dir, "plugins", "remember-model.mjs")
                existing = _read_json(path)
                document = build_opencode_config(
                    existing,
                    gateway_url,
                    key,
                    local_catalogues,
                    plugin_path=plugin_path,
                )
                if not document.get("provider"):
                    raise ValueError("the key has no reachable provider pools")
                _atomic_write(plugin_path, REMEMBER_MODEL_PLUGIN_SOURCE)
                _atomic_write(path, json.dumps(document, indent=2, sort_keys=True) + "\n")
                results.append((client_id, status, ", ".join(sorted(document["provider"]))))
                installed_clients.append(client_id)
            elif client_id == "omp":
                catalogues = get_catalogues()
                path = _omp_models_path(home)
                existing = _read_omp_document(path)
                document, installed = build_omp_document(existing, gateway_url, key, catalogues)
                _atomic_write(path, document)
                results.append((client_id, status, ", ".join(installed)))
                installed_clients.append(client_id)
            else:
                changes = build_changes(base_home, key, gateway_url, [client_id])
                for path, text in changes.items():
                    _atomic_write(path, text)
                results.append((client_id, status, ", ".join(changes)))
                installed_clients.append(client_id)
        except (OSError, ValueError) as error:
            failures += 1
            results.append((client_id, "error", str(error)))

    terminal.write("\n")
    for client_id, status, detail in results:
        terminal.write("  %-10s %-10s %s\n" % (client_id, status, detail))

    if installed_clients:
        terminal.write(
            "\nInstalled Hub William gateway for %s.\n" % ", ".join(installed_clients)
        )
        terminal.write("Restart the selected agent CLIs to load the new gateway.\n")
        if "claude" in installed_clients:
            terminal.write(
                "Claude Code: use /model to pick any Claude model your Hub accounts have.\n"
            )
        if "grok" in installed_clients:
            terminal.write(
                "Grok: signs in with your Hub key in place of an xAI login. "
                "Use /model to switch models.\n"
            )
        if "agy" in installed_clients:
            terminal.write(
                "Open a new shell before starting AGY so its environment is loaded.\n"
            )
        if "opencode" in installed_clients:
            terminal.write(
                "OpenCode: run opencode, use /models to switch models and /variants for effort.\n"
            )
        if "omp" in installed_clients:
            terminal.write("OMP: run omp and use /model to switch provider or model.\n")
    terminal.flush()
    return 1 if failures else 0


class _TerminalStream:
    def __init__(self, reader, writer):
        self._reader = reader
        self._writer = writer

    def fileno(self):
        return self._reader.fileno()

    def isatty(self):
        return self._writer.isatty()

    def read(self, size=-1):
        return self._reader.read(size)

    def readline(self, size=-1):
        return self._reader.readline(size)

    def write(self, text):
        return self._writer.write(text)

    def flush(self):
        self._writer.flush()


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if (args.tool or args.yes) and (args.key is not None or args.remove):
            return install(sys.stderr, args)
        with open("/dev/tty", "r", encoding="utf-8") as tty_in, open(
            "/dev/tty", "w", buffering=1, encoding="utf-8"
        ) as tty_out:
            return install(_TerminalStream(tty_in, tty_out), args)
    except (OSError, ValueError) as error:
        sys.stderr.write("gateway installer: %s\n" % error)
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("\nGateway installation cancelled.\n")
        return 130


if __name__ == "__main__":
    sys.exit(main())
