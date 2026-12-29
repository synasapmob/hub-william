#!/usr/bin/env python3
"""Validate the shared catalogue and generate its distribution artifacts.

No network or credentials are needed. Live model discovery stays in the gateway;
this command distributes reviewed metadata, never guesses new available models.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "apps/api/src/utils/provider_catalogue/catalogue.json"
CAPABILITIES = {"chat", "image_input", "realtime_audio"}
EFFORTS = {"minimal", "low", "medium", "high", "xhigh", "max", "ultra"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict), "expected an object")
    require(set(required) <= value.keys(), "missing fields: " + str(set(required) - value.keys()))
    require(value.keys() <= set(required) | set(optional), "unknown fields: " + str(value.keys() - set(required) - set(optional)))


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]*", value), "invalid identifier: " + str(value))


def rust_variant(identifier):
    return "".join(part.capitalize() for part in re.split(r"[-_]", identifier))


def bash_single_quoted(value):
    return "'" + str(value).replace("'", "'\\''") + "'"


def bash_array(name, values):
    return name + "=(" + " ".join(bash_single_quoted(v) for v in values) + ")"


def embedded_json(name, value):
    # Escape apostrophes as JSON Unicode sequences so metadata cannot terminate
    # the standalone Python script's triple-quoted string.
    payload = json.dumps(value, indent=2, ensure_ascii=False).replace("'", "\\u0027")
    return name + " = json.loads(r'''\n" + payload + "\n''')"


def path(value):
    require(isinstance(value, str) and value.startswith("/gateway/") and ".." not in value and "#" not in value and not any(c.isspace() for c in value), "invalid gateway path")


def unique(values, label):
    require(len(values) == len(set(values)), "duplicate " + label)


def validate(catalogue):
    fields(catalogue, ("schema_version", "providers", "call_profiles", "surfaces", "opencode_default_providers", "retired_hub_ids"))
    require(type(catalogue["schema_version"]) is int and catalogue["schema_version"] == 1, "unsupported catalogue schema version")
    require(isinstance(catalogue["providers"], list) and catalogue["providers"], "providers must be nonempty")
    for p in catalogue["providers"]:
        fields(p, ("id", "label", "connect_label", "icon", "catalogue_key", "hub_id", "auth", "usage_metrics", "chat_capabilities", "discovery", "gateway", "clients", "models"), ("native_cli",))
        for key in ("id", "catalogue_key", "hub_id"):
            identifier(p[key])
        require(p["hub_id"].startswith("hub-"), "managed provider IDs must start with hub-")
        for key in ("label", "connect_label", "icon"):
            require(isinstance(p[key], str) and p[key], "empty provider " + key)
        require(p["icon"].startswith("assets/") and ".." not in p["icon"], "icon must be a local asset")
        require(type(p["usage_metrics"]) is bool, "usage_metrics must be boolean")
        require(set(p["chat_capabilities"]) <= {"chat", "image_input"} and "chat" in p["chat_capabilities"], "invalid chat capabilities")
        fields(p["auth"], ("kind",), ("connect_path", "key_placeholder"))
        require(p["auth"]["kind"] in ("oauth", "api_key"), "invalid auth kind")
        if p["auth"]["kind"] == "api_key":
            require(p["auth"].get("connect_path") == "/agent-connections/" + p["id"] and p["auth"].get("key_placeholder"), "API-key connection metadata is incomplete")
        fields(p["discovery"], ("strategy", "docs_url"), ("hidden_models",))
        require(p["discovery"]["strategy"] in ("official_docs", "live_account"), "invalid discovery strategy")
        hidden = p["discovery"].get("hidden_models", [])
        require(not hidden or p["discovery"]["strategy"] == "live_account", "hidden_models applies to live_account discovery")
        require(all(isinstance(h, str) and re.fullmatch(r"[A-Za-z0-9*._/-]+", h) and h.strip("*") for h in hidden), "invalid hidden model pattern")
        unique(hidden, "hidden model pattern")
        require(p["discovery"]["docs_url"].startswith("https://"), "official source must use HTTPS")
        fields(p["gateway"], ("base_path", "models_path", "owned_by"))
        path(p["gateway"]["base_path"])
        path(p["gateway"]["models_path"])
        fields(p["clients"], (), ("opencode", "omp"))
        oc = p["clients"].get("opencode")
        if oc:
            fields(oc, ("npm", "auth", "effort_option", "metadata_adapter", "preferred_models"), ("base_path",))
            if "base_path" in oc:
                path(oc["base_path"])
            require(oc["npm"] in ("@ai-sdk/openai", "@ai-sdk/anthropic", "@ai-sdk/google"), "unknown OpenCode transport adapter")
            require(oc["auth"] in ("api_key", "auth_token", "bearer_header"), "invalid OpenCode auth")
            require(oc["effort_option"] in (None, "effort", "reasoningEffort"), "invalid effort option")
            require(oc["metadata_adapter"] in (None, "codex_app_server"), "unknown metadata adapter")
        if "omp" in p["clients"]:
            fields(p["clients"]["omp"], ("api",))
            require(p["clients"]["omp"]["api"] in ("openai-responses", "anthropic-messages", "google-generative-ai"), "unknown OMP transport adapter")
        for m in p["models"]:
            fields(m, ("id", "name", "status", "capabilities"), ("reasoning_efforts",))
            require(isinstance(m["id"], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", m["id"]), "invalid model ID")
            require(isinstance(m["name"], str) and m["name"], "empty model name")
            require(m["status"] in ("current", "preview", "deprecated"), "invalid model status")
            require(isinstance(m["capabilities"], list) and m["capabilities"] and set(m["capabilities"]) <= CAPABILITIES, "invalid model capabilities")
            unique(m["capabilities"], "capability")
            if "reasoning_efforts" in m:
                require(isinstance(m["reasoning_efforts"], list) and set(m["reasoning_efforts"]) <= EFFORTS, "invalid reasoning efforts")
                unique(m["reasoning_efforts"], "reasoning effort")
        unique([m["id"] for m in p["models"]], "model ID within " + p["id"])
        current_chat = {m["id"] for m in p["models"] if m["status"] != "deprecated" and "chat" in m["capabilities"]}
        require(current_chat, "provider must define at least one current Chat model")
        require(not any(re.fullmatch(".*".join(map(re.escape, h.split("*"))), mid) for h in hidden for mid in current_chat), "hidden_models must not match a current Chat model")
        if oc:
            require(set(oc["preferred_models"]) <= current_chat, "preferred model must be a current Chat model")
        if "native_cli" in p:
            cli = p["native_cli"]
            fields(cli, ("id", "label", "path", "base_path", "protocol"), ("wire_api", "model_provider", "retired_model_key"))
            require(cli["id"] in ("codex", "claude", "agy", "grok"), "unknown native CLI renderer")
            if cli["id"] == "codex":
                require(cli.get("wire_api") == "responses", "Codex native metadata is incomplete")
            if cli["id"] == "agy":
                require(cli.get("model_provider") == "gemini", "AGY native metadata is incomplete")
            if cli["id"] == "grok":
                require(cli.get("retired_model_key"), "Grok native metadata is incomplete")
            require(isinstance(cli["path"], str) and cli["path"].startswith(".") and ".." not in cli["path"], "invalid native CLI config path")
            path(cli["base_path"])
    for key in ("id", "label", "catalogue_key", "hub_id"):
        unique([p[key] for p in catalogue["providers"]], "provider " + key)
    unique([rust_variant(p["id"]) for p in catalogue["providers"]], "Rust provider variant")
    require(isinstance(catalogue["retired_hub_ids"], list), "retired_hub_ids must be a list")
    for retired in catalogue["retired_hub_ids"]:
        identifier(retired)
        require(retired.startswith("hub-"), "retired provider IDs must start with hub-")
    unique([p["hub_id"] for p in catalogue["providers"]] + catalogue["retired_hub_ids"], "managed provider ID")
    unique([p["native_cli"]["id"] for p in catalogue["providers"] if "native_cli" in p], "native CLI")
    providers = {p["id"]: p for p in catalogue["providers"]}
    fields(catalogue["surfaces"], ("agents", "connect", "playground", "installers"))
    for surface, order in catalogue["surfaces"].items():
        # A provider left off a web surface is hidden there; the installers serve every provider.
        require(isinstance(order, list) and order and set(order) <= set(providers), "surface lists an unknown provider: " + surface)
        require(surface != "installers" or set(order) == set(providers), "surface must list each provider: " + surface)
        unique(order, "surface provider")
    require(set(catalogue["opencode_default_providers"]) <= set(providers), "unknown default provider")
    for pid in catalogue["opencode_default_providers"]:
        require("opencode" in providers[pid]["clients"], "default provider must support OpenCode")
    for call in catalogue["call_profiles"]:
        fields(call, ("id", "provider", "name", "kind", "transport", "selector_model", "availability", "models"))
        identifier(call["id"])
        require(call["provider"] in providers, "unknown call provider")
        definitions = {m["id"]: m for m in providers[call["provider"]]["models"]}
        require(call["kind"] == "native_realtime" and call["provider"] == "chatgpt" and call["transport"] == "codex_v3_webrtc" and call["availability"] == "chat_catalogue", "unknown native call adapter")
        roles = {"realtime": "realtime_audio"}
        selector_role = "realtime"
        require(set(call["models"]) == set(roles), "missing call pipeline roles")
        for role, capability in roles.items():
            model = definitions.get(call["models"][role])
            require(model and model["status"] != "deprecated" and capability in model["capabilities"], "call dependency is unavailable or has the wrong capability")
        require(call["selector_model"] == call["models"][selector_role], "call selector must match its native/Chat model")
    unique([c["id"] for c in catalogue["call_profiles"]], "call profile")
    unique([c["id"].upper().replace('-', '_') for c in catalogue["call_profiles"]], "Rust call constant")
    unique([(c["provider"], c["selector_model"]) for c in catalogue["call_profiles"]], "call selector")
    return catalogue


def formatted(text, parser):
    result = subprocess.run(["pnpm", "--dir", "apps/frontend", "exec", "prettier", "--parser", parser], cwd=ROOT, input=text, text=True, capture_output=True, check=True)
    return result.stdout


def replace_block(text, begin, end, body):
    require(text.count(begin) == 1 and text.count(end) == 1, "missing or duplicate generated markers: " + begin)
    before, rest = text.split(begin, 1)
    _, after = rest.split(end, 1)
    return before + begin + "\n" + body.rstrip() + "\n" + end + after


def installer_data(catalogue, client):
    by_id = {p["id"]: p for p in catalogue["providers"]}
    result = {}
    for pid in catalogue["surfaces"]["installers"]:
        p = by_id[pid]
        if client not in p["clients"]:
            continue
        entry = {"id": pid, "hub_id": p["hub_id"], "name": "Hub William · " + p["connect_label"], **p["gateway"], **p["clients"][client]}
        if client == "opencode" and entry["metadata_adapter"]:
            entry["model_metadata"] = [m for m in p["models"] if "chat" in m["capabilities"] and m["status"] != "deprecated"]
        result[p["catalogue_key"]] = entry
    return result


def artifacts(catalogue):
    providers = catalogue["providers"]
    ts_template = (ROOT / "scripts/provider-catalogue/typescript.template").read_text()
    ts = ts_template.replace("__PROVIDER_IDS__", " | ".join(json.dumps(p["id"]) for p in providers))
    ts = ts.replace("__PROVIDER_LABELS__", " | ".join(json.dumps(p["label"]) for p in providers))
    ts = ts.replace("__API_KEY_PROVIDERS__", " | ".join(json.dumps(p["id"]) for p in providers if p["auth"]["kind"] == "api_key") or "never")
    ts = ts.replace("__API_KEY_PATHS__", " | ".join(json.dumps(p["auth"]["connect_path"]) for p in providers if p["auth"]["kind"] == "api_key") or "never")
    ts = ts.replace("__CATALOGUE__", json.dumps(catalogue, indent=2, ensure_ascii=False))
    yield "apps/frontend/src/services/provider-catalogue/provider-catalogue.generated.ts", formatted(ts, "typescript")

    rust = ['// Generated by scripts/provider-catalogue/provider-catalogue.py. Edit catalogue.json.\n', 'use serde::{Deserialize, Serialize};\nuse utoipa::ToSchema;\n', '#[derive(Clone, Copy, Debug, Deserialize, Eq, Hash, PartialEq, Serialize, ToSchema)]\n#[serde(rename_all = "snake_case")]\npub enum AgentProvider {']
    rust.extend('    #[serde(rename = ' + json.dumps(p["id"]) + ')]\n    ' + rust_variant(p["id"]) + ',' for p in providers)
    rust.append('}\nimpl AgentProvider {\n    pub(crate) const ALL: [Self; ' + str(len(providers)) + '] = [')
    rust.extend('Self::' + rust_variant(p["id"]) + ',' for p in providers)
    rust.append('];\n    pub(crate) fn as_str(self) -> &\'static str {\n        match self {')
    rust.extend('Self::' + rust_variant(p["id"]) + ' => ' + json.dumps(p["id"]) + ',' for p in providers)
    rust.append('}\n}\n}\n')
    for call in catalogue["call_profiles"]:
        for role, mid in call["models"].items():
            name = 'CALL_' + call["id"].upper().replace('-', '_') + '_' + role.upper() + '_MODEL'
            rust.append('pub(crate) const ' + name + ': &str = ' + json.dumps(mid) + ';')
    result = subprocess.run(["rustfmt", "--edition", "2024"], input='\n'.join(rust)+'\n', text=True, capture_output=True, check=True)
    yield "apps/api/src/utils/provider_catalogue/generated.rs", result.stdout

    for client in ("opencode", "omp", "gateway"):
        filename = "contributors/default/tools/" + client + "/" + client + ".py"
        by_id = {p["id"]: p for p in providers}
        managed_ids = tuple([p["hub_id"] for p in providers] + catalogue["retired_hub_ids"])
        default_providers = [by_id[pid]["catalogue_key"] for pid in catalogue["opencode_default_providers"]]
        if client == "gateway":
            data = {p["native_cli"]["id"]: p["native_cli"] for p in providers if "native_cli" in p}
            body = embedded_json("NATIVE_CLIENTS", data)
            body += "\n" + embedded_json("OPENCODE_CATALOGUE", installer_data(catalogue, "opencode"))
            body += "\n" + embedded_json("OMP_CATALOGUE", installer_data(catalogue, "omp"))
            body += "\nMANAGED_PROVIDER_IDS = " + repr(managed_ids)
            body += "\nOPENCODE_DEFAULT_PROVIDERS = " + repr(default_providers)
        else:
            body = embedded_json("PROVIDER_CATALOGUE", installer_data(catalogue, client))
            body += "\nMANAGED_PROVIDER_IDS = " + repr(managed_ids)
            if client == "opencode":
                body += "\nDEFAULT_PROVIDERS = " + repr(default_providers)
        text = (ROOT / filename).read_text()
        yield filename, replace_block(text, "# provider-catalogue: begin (generated)", "# provider-catalogue: end", body)

    gateway_sh = "apps/api/src/api/gateway/install/gateway.sh"
    oc_data = installer_data(catalogue, "opencode")
    omp_data = installer_data(catalogue, "omp")
    native_data = {p["native_cli"]["id"]: p["native_cli"] for p in providers if "native_cli" in p}
    by_id = {p["id"]: p for p in providers}
    ordered_keys = list(oc_data.keys())
    codex_meta_lines = [
        "|".join([m["id"], m["name"], ",".join(m.get("reasoning_efforts", []))])
        for m in oc_data["codex"].get("model_metadata", [])
    ]
    sh_lines = [
        bash_array("MANAGED_PROVIDER_IDS", [p["hub_id"] for p in providers] + catalogue["retired_hub_ids"]),
        bash_array("PROVIDER_KEYS", ordered_keys),
        bash_array("PROVIDER_HUB_IDS", [oc_data[k]["hub_id"] for k in ordered_keys]),
        bash_array("PROVIDER_NAMES", [oc_data[k]["name"] for k in ordered_keys]),
        bash_array("PROVIDER_BASE_PATHS", [oc_data[k]["base_path"] for k in ordered_keys]),
        bash_array("PROVIDER_MODELS_PATHS", [oc_data[k]["models_path"] for k in ordered_keys]),
        bash_array("OPENCODE_NPMS", [oc_data[k]["npm"] for k in ordered_keys]),
        bash_array("OPENCODE_AUTHS", [oc_data[k]["auth"] for k in ordered_keys]),
        bash_array("OPENCODE_EFFORT_OPTIONS", [oc_data[k]["effort_option"] or "" for k in ordered_keys]),
        bash_array("OPENCODE_DEFAULT_PROVIDERS", [by_id[pid]["catalogue_key"] for pid in catalogue["opencode_default_providers"]]),
        bash_array("OMP_APIS", [omp_data[k]["api"] for k in ordered_keys]),
        "CODEX_BASE_PATH=" + bash_single_quoted(native_data["codex"]["base_path"]),
        "CODEX_WIRE_API=" + bash_single_quoted(native_data["codex"]["wire_api"]),
        "CLAUDE_BASE_PATH=" + bash_single_quoted(native_data["claude"]["base_path"]),
        "AGY_BASE_PATH=" + bash_single_quoted(native_data["agy"]["base_path"]),
        "AGY_MODEL_PROVIDER=" + bash_single_quoted(native_data["agy"]["model_provider"]),
        "GROK_BASE_PATH=" + bash_single_quoted(native_data["grok"]["base_path"]),
        "GROK_RETIRED_MODEL_KEY=" + bash_single_quoted(native_data["grok"]["retired_model_key"]),
        "OPENCODE_CODEX_METADATA=" + bash_single_quoted("\n".join(codex_meta_lines)),
    ]
    sh_text = (ROOT / gateway_sh).read_text()
    yield gateway_sh, replace_block(sh_text, "# provider-catalogue: begin (generated)", "# provider-catalogue: end", "\n".join(sh_lines))

    rows = ["| Provider | Chat models in the reviewed catalogue | Call | Client protocol |", "|---|---|---|---|"]
    by_id = {p["id"]: p for p in providers}
    for client in ("opencode", "omp", "gateway"):
        body = rows[:]
        for pid in catalogue["surfaces"]["installers"]:
            p = by_id[pid]
            if client == "gateway" and "native_cli" not in p:
                continue
            if client != "gateway" and client not in p["clients"]:
                continue
            models = ", ".join('`'+m["id"]+'`'+(' (preview)' if m["status"] == "preview" else '') for m in p["models"] if "chat" in m["capabilities"] and m["status"] != "deprecated")
            calls = [c for c in catalogue["call_profiles"] if c["provider"] == pid]
            call = "; ".join("Playground: " + ("native realtime" if c["kind"] == "native_realtime" else "Local STT → Chat → TTS") for c in calls) or "—"
            protocol = p["native_cli"]["protocol"] if client == "gateway" else p["clients"][client]["npm" if client == "opencode" else "api"]
            body.append('| '+p["connect_label"]+' | '+models+' | '+call+' | `'+protocol+'` |')
        body.append("\nGenerated from `apps/api/src/utils/provider_catalogue/catalogue.json`. Model availability is checked live through Hub; this reviewed snapshot is not proof of account access. Call profiles are Playground-only; coding-client lists contain only chat-capable model IDs.")
        filename = 'contributors/default/tools/'+client+'/'+client+'.md'
        text = (ROOT/filename).read_text()
        yield filename, replace_block(text, "<!-- provider-catalogue: begin (generated) -->", "<!-- provider-catalogue: end -->", formatted('\n'.join(body)+'\n', 'markdown'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if generated consumers differ; never write")
    args = parser.parse_args()
    catalogue = validate(json.loads(SOURCE.read_text()))
    changed = []
    for filename, content in artifacts(catalogue):
        target = ROOT / filename
        if target.exists() and target.read_text() == content:
            continue
        changed.append(filename)
        if not args.check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
    if args.check and changed:
        raise ValueError("stale catalogue artifacts; run pnpm catalogue:generate:\n" + '\n'.join(changed))
    print("Catalogue valid; " + (str(len(changed)) + " artifacts generated." if not args.check else "all consumers are synchronized."))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print("Provider catalogue: " + str(error), file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr, file=sys.stderr)
        sys.exit(1)
