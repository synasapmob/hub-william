import { describe, expect, it } from "vitest";

import {
  GATEWAY_KEY_PLACEHOLDER,
  gatewayAgentConfigs,
  gatewayInstallCommand,
  resolveGatewayOrigin,
} from "./utils.gateway-config";

describe("resolveGatewayOrigin", () => {
  it("keeps an absolute API origin", () => {
    expect(
      resolveGatewayOrigin("https://hub.example", {
        apiBaseUrl: "http://localhost:8080/",
      }),
    ).toBe("http://localhost:8080");
  });

  it("resolves a same-origin /api prefix against the site", () => {
    expect(
      resolveGatewayOrigin("https://hub.example", { apiBaseUrl: "/api" }),
    ).toBe("https://hub.example/api");
  });
});

describe("gatewayInstallCommand", () => {
  it("pipes gateway.sh into bash without placing the key in shell history", () => {
    expect(
      gatewayInstallCommand({
        installerUrl: "https://hub.example/tools/@default/gateway.sh",
      }),
    ).toBe("curl -fsSL https://hub.example/tools/@default/gateway.sh | bash");
  });

  it("appends the key placeholder as a positional argument when includeKey is enabled", () => {
    expect(
      gatewayInstallCommand({
        installerUrl: "https://hub.example/tools/@default/gateway.sh",
        includeKey: true,
      }),
    ).toBe(
      `curl -fsSL https://hub.example/tools/@default/gateway.sh | bash -s -- '${GATEWAY_KEY_PLACEHOLDER}'`,
    );
  });
});

describe("gatewayAgentConfigs", () => {
  const configs = gatewayAgentConfigs("https://hub.example/api");
  const byAgent = Object.fromEntries(
    configs.map((config) => [config.agent, config]),
  );

  it("writes the Codex provider Codex actually sends Responses through", () => {
    expect(byAgent.codex).toMatchObject({
      path: "~/.codex/config.toml",
      protocol: "OpenAI Responses",
    });
    expect(byAgent.codex?.source).toContain('model_provider = "hub-william"');
    expect(byAgent.codex?.source).toContain("[model_providers.hub-william]");
    expect(byAgent.codex?.source).toContain(
      'base_url = "https://hub.example/api/gateway/openai/v1"',
    );
    expect(byAgent.codex?.source).toContain(
      `experimental_bearer_token = "${GATEWAY_KEY_PLACEHOLDER}"`,
    );
    expect(byAgent.codex?.source).toContain('wire_api = "responses"');
  });

  it("stops the Claude base URL before /v1 so the CLI can append it", () => {
    expect(byAgent.claude?.path).toBe("~/.claude/settings.json");
    expect(JSON.parse(byAgent.claude?.source ?? "{}")).toEqual({
      env: {
        ANTHROPIC_AUTH_TOKEN: GATEWAY_KEY_PLACEHOLDER,
        ANTHROPIC_BASE_URL: "https://hub.example/api/gateway/claude",
        CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY: "1",
      },
    });
  });

  it("points Grok at the OpenAI-compatible gateway", () => {
    expect(byAgent.grok?.path).toBe("~/.grok/config.toml");
    expect(byAgent.grok?.source).toContain(
      'models_base_url = "https://hub.example/api/gateway/grok/v1"',
    );
    expect(byAgent.grok?.source).toContain(
      'cli_chat_proxy_base_url = "https://hub.example/api/gateway/grok/v1"',
    );
    expect(byAgent.grok?.source).toContain(
      `auth_provider_command = "printf %s ${GATEWAY_KEY_PLACEHOLDER}"`,
    );
  });

  it("points AGY native Gemini mode at the subscription gateway", () => {
    expect(JSON.parse(byAgent["agy-settings"]?.source ?? "{}")).toEqual({
      modelProvider: "gemini",
    });
    expect(byAgent["agy-shell"]?.source).toContain(
      "GOOGLE_GEMINI_BASE_URL='https://hub.example/api/gateway/gemini'",
    );
    expect(byAgent["agy-shell"]?.source).toContain(
      `GEMINI_API_KEY='${GATEWAY_KEY_PLACEHOLDER}'`,
    );
  });
});
