# Agent gateway installer

Connect Codex, Claude Code, Antigravity (AGY), Grok, OpenCode, and OMP to a Hub William gateway key without
replacing the rest of their machine configuration.

Create the key once on `/agents`. After that, either run the installer or paste
the matching block into the agent config yourself. Restart the selected CLI so
it loads the new upstream.

## Interactive install

The server generates `gateway.sh` with the Hub William gateway URL already
baked in, so you do not need to pass `--url`:

```bash
curl -fsSL https://<hub-william-origin>/tools/@default/gateway.sh | bash -s -- 'YOUR_GATEWAY_KEY'
```

Omit `-s -- 'YOUR_GATEWAY_KEY'` to enter your key in a hidden prompt instead so
it stays out of shell history:

```bash
curl -fsSL https://<hub-william-origin>/tools/@default/gateway.sh | bash
```

Copy the command from `/tools?node=default/gateway` so the origin matches the site you
are using.

The installer auto-detects installed tools on your machine and groups them into
**Hub William configured**, **Detected**, and **Not detected** (pre-selecting
configured and detected clients). Use `↑/↓` to move, `Space` to toggle `[x]`,
`←/→` to switch between install/refresh and uninstall, `a` to toggle all/none,
`Enter` to apply to the selected clients, or `Escape` to quit without writing.
When installing or refreshing without an inline key, the installer asks for your
key once in a hidden prompt after the selection. You can also pass
`--tool codex,opencode` (or `--tool all`), `--yes`, or `--remove` for
non-interactive runs.

`--key` is visible in your shell history; the hidden prompt exists for that
reason. Existing configuration files receive a one-time `.hub-william.bak`
backup. The live files are written atomically with owner-only permissions.

## Destinations

| Agent | File | Gateway protocol |
| --- | --- | --- |
| Codex | `~/.codex/config.toml` | OpenAI Responses |
| Claude Code | `~/.claude/settings.json` | Anthropic Messages |
| Antigravity (AGY) | `~/.gemini/antigravity-cli/settings.json` and shell profile | Gemini native API via Google OAuth |
| Grok | `~/.grok/config.toml` | OpenAI-compatible chat |
| OpenCode | `~/.config/opencode/opencode.json` | Multi-provider live discovery (`@ai-sdk/*`) |
| OMP | `~/.omp/agent/models.yml` | Multi-provider live discovery (`openai-responses`, `anthropic-messages`, `google-generative-ai`) |

Enter the key shown once when you created it at the installer's hidden prompt.
Replace `https://<hub-william-origin>/api` with the origin printed on the Tools
page. In the manual configuration examples below, replace `YOUR_GATEWAY_KEY`
with your key.

## Codex

`~/.codex/config.toml`

```toml
model_provider = "hub-william"

[model_providers.hub-william]
name = "Hub William"
base_url = "https://<hub-william-origin>/api/gateway/openai/v1"
experimental_bearer_token = "YOUR_GATEWAY_KEY"
wire_api = "responses"
```

Leave every other table in that file alone. `wire_api = "responses"` is
required: Codex talks to `/gateway/openai/v1/responses`.

## Claude Code

`~/.claude/settings.json` — merge these into `env`, do not replace the rest of
the file:

```json
{
  "env": {
    "ANTHROPIC_BASE_URL": "https://<hub-william-origin>/api/gateway/claude",
    "ANTHROPIC_AUTH_TOKEN": "YOUR_GATEWAY_KEY",
    "CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY": "1"
  }
}
```

Claude appends `/v1/messages` itself, so the base URL stops at `/gateway/claude`.
The last variable makes Claude Code read the models of your Hub accounts at every
start, so `/model` shows a new model without another install.

## Antigravity (AGY)

Set direct Gemini mode in `~/.gemini/antigravity-cli/settings.json` without
replacing unrelated settings:

```json
{
  "modelProvider": "gemini"
}
```

Add the installer-managed block to the active `~/.zshrc`, `~/.bashrc`, or
`~/.profile`:

```bash
# >>> hub-william agy >>>
export GOOGLE_GEMINI_BASE_URL='https://<hub-william-origin>/api/gateway/gemini'
export GEMINI_API_KEY='YOUR_GATEWAY_KEY'
# <<< hub-william agy <<<
```

AGY sends the Hub key only to Hub William. Hub William exchanges it for the
encrypted Google OAuth connection upstream, so this configuration uses the
connected Gemini subscription instead of separate Developer API billing. Open
a new shell after installation so the managed environment block is loaded.

## Grok

`~/.grok/config.toml`

```toml
[endpoints]
models_base_url = "https://<hub-william-origin>/api/gateway/grok/v1"
cli_chat_proxy_base_url = "https://<hub-william-origin>/api/gateway/grok/v1"

[auth]
auth_provider_command = "printf %s YOUR_GATEWAY_KEY"
auth_provider_label = "Hub William"
```

Grok signs in with the Hub key at its next start and fills `/model` from your Hub
accounts. The Hub key takes the place of an xAI login. Keep both URLs: without
`cli_chat_proxy_base_url` Grok sends the key to xAI's own servers.

To undo this by hand, run `grok logout` before you delete the lines above, then
`grok login` to use an xAI account again.

## Shared provider catalogue

<!-- provider-catalogue: begin (generated) -->
| Provider | Chat models in the reviewed catalogue                                                                                                                                                                                                                                                                                                                                                                                         | Call                        | Client protocol                      |
| -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------- | ------------------------------------ |
| ChatGPT  | `gpt-6-astra`, `gpt-6-sol`, `gpt-6-luna`, `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`                                                                                                                                                                                                                                                                                                                                      | Playground: native realtime | `OpenAI Responses`                   |
| Claude   | `claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`                                                                                                                                                                                                                                                                                                                                                | —                           | `Anthropic Messages`                 |
| Gemini   | `gemini-4-argon-high`, `gemini-4-argon-medium`, `gemini-4-argon-low`, `gemini-3.8-flash-high`, `gemini-3.8-flash-medium`, `gemini-3.8-flash-low`, `gemini-3.7-flash-high`, `gemini-3.7-flash-medium`, `gemini-3.7-flash-low`, `gemini-3.6-flash-high`, `gemini-3.6-flash-medium`, `gemini-3.6-flash-low`, `gemini-3.1-pro-high`, `gemini-3.1-pro-low`, `claude-sonnet-4-6`, `claude-opus-4-6-thinking`, `gpt-oss-120b-medium` | —                           | `Gemini native API via Google OAuth` |
| Grok     | `grok-4.7`                                                                                                                                                                                                                                                                                                                                                                                                                    | —                           | `OpenAI-compatible chat`             |

Generated from `apps/api/src/utils/provider_catalogue/catalogue.json`. Model availability is checked live through Hub; this reviewed snapshot is not proof of account access. Call profiles are Playground-only; coding-client lists contain only chat-capable model IDs.
<!-- provider-catalogue: end -->
