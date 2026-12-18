import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSession from "@/components/workspace-shell/workspace-shell-session";
import createQueryClient from "@/utils/utils.query-client";

import AgentsConnectDialog from "./agents-connect-dialog";

interface ApiResponseOptions {
  method?: string;
  pathname: string;
}

function jsonResponse(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {
    headers: { "Content-Type": "application/json" },
    status,
  });
}

function requestOptions(
  input: RequestInfo | URL,
  init?: RequestInit,
): ApiResponseOptions {
  const request = input instanceof Request ? input : null;
  const url = new URL(request?.url ?? String(input));
  return {
    method: init?.method ?? request?.method ?? "GET",
    pathname: url.pathname,
  };
}

function renderDialog(fetchImplementation: typeof fetch) {
  const queryClient = createQueryClient();
  vi.stubGlobal("fetch", vi.fn(fetchImplementation));
  render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <WorkspaceShellSession>
          <AgentsConnectDialog />
        </WorkspaceShellSession>
      </TooltipProvider>
    </QueryClientProvider>,
  );
  return queryClient;
}

beforeEach(() => {
  // JSDOM has no layout observer; the tooltip geometry is browser-verified.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = vi.fn();
      unobserve = vi.fn();
      disconnect = vi.fn();
    },
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("AgentsConnectDialog", () => {
  it("opens the official provider URL returned by the backend", async () => {
    const popup = {
      close: vi.fn(),
      location: { replace: vi.fn() },
      opener: window,
    };
    vi.spyOn(window, "open").mockReturnValue(popup as unknown as Window);
    renderDialog(async (input, init) => {
      const request = requestOptions(input, init);
      if (request.pathname === "/auth/session") {
        return jsonResponse({
          user: { id: "user-1", recovery_email: null, username: "syn" },
        });
      }
      if (request.pathname === "/agent-connections/start") {
        return jsonResponse(
          {
            account_label: null,
            authorization: {
              authorization_url:
                "https://claude.com/cai/oauth/authorize?code=true",
              expires_at: "2026-09-09T12:00:00Z",
              poll_after_seconds: 5,
              requires_callback_url: true,
              user_code: null,
            },
            created_at: "2026-09-09T11:45:00Z",
            failure_message: null,
            id: "8c4b1408-a1f1-4f70-853f-2fd0916c2e25",
            plan: null,
            provider: "claude",
            status: "pending",
            updated_at: "2026-09-09T11:45:00Z",
          },
          201,
        );
      }
      return jsonResponse([]);
    });

    const user = userEvent.setup();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Connect Agent" }),
      ).toBeEnabled(),
    );
    await user.click(screen.getByRole("button", { name: "Connect Agent" }));
    const gemini = screen.getByRole("button", { name: /gemini/i });
    expect(gemini).toBeDisabled();
    await user.hover(gemini.parentElement!);
    expect(
      await screen.findByRole("tooltip", {
        name: /don't support connecting gemini/i,
      }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /claude/i }));

    expect(window.open).toHaveBeenCalledWith(
      "about:blank",
      "hub-william-agent-connect",
      "popup,width=720,height=820",
    );
    await waitFor(() =>
      expect(popup.location.replace).toHaveBeenCalledWith(
        "https://claude.com/cai/oauth/authorize?code=true",
      ),
    );
    expect(popup.opener).toBeNull();
    expect(screen.getByText("Paste the callback URL")).toBeVisible();
    expect(screen.getByLabelText("Callback URL or code")).toBeVisible();
  });

  it.each([
    ["deepseek", "DeepSeek", "sk-deepseek-secret-1234"],
    ["groq", "Groq", "gsk_groq_test_secret_1234"],
  ])(
    "connects a %s key without opening an OAuth popup",
    async (provider, label, key) => {
      const open = vi.spyOn(window, "open");
      const queryClient = renderDialog(async (input, init) => {
        const request = requestOptions(input, init);
        if (request.pathname === "/auth/session") {
          return jsonResponse({
            user: { id: "user-1", recovery_email: null, username: "syn" },
          });
        }
        if (
          request.pathname === `/agent-connections/${provider}` &&
          request.method === "POST"
        ) {
          return jsonResponse(
            {
              account_label: "••••1234",
              availability_status: "active",
              authorization: null,
              created_at: "2026-09-15T01:00:00Z",
              failure_message: null,
              id: "8c4b1408-a1f1-4f70-853f-2fd0916c2e25",
              plan: "API",
              provider,
              status: "connected",
              updated_at: "2026-09-15T01:00:00Z",
            },
            201,
          );
        }
        return jsonResponse([]);
      });

      const accountQueries = [
        ["agent-pools", "user-1"],
        ["organizations", "team", "agents"],
        ["playground", "models", "user-1", provider],
      ];
      for (const queryKey of accountQueries)
        queryClient.setQueryData(queryKey, []);

      const user = userEvent.setup();
      await waitFor(() =>
        expect(
          screen.getByRole("button", { name: "Connect Agent" }),
        ).toBeEnabled(),
      );
      await user.click(screen.getByRole("button", { name: "Connect Agent" }));
      await user.click(screen.getByRole("button", { name: label }));
      const input = screen.getByLabelText(`${label} API key`);
      expect(input).toHaveAttribute("type", "password");
      await user.type(input, key);
      await user.click(
        screen.getByRole("button", { name: `Connect ${label}` }),
      );

      await waitFor(() =>
        expect(screen.getByText("Agent connected")).toBeVisible(),
      );
      expect(open).not.toHaveBeenCalled();
      for (const queryKey of accountQueries) {
        expect(queryClient.getQueryState(queryKey)?.isInvalidated).toBe(true);
      }
    },
  );

  it("keeps providers available without connection-count badges", async () => {
    renderDialog(async (input, init) => {
      const request = requestOptions(input, init);
      if (request.pathname === "/auth/session") {
        return jsonResponse({
          user: { id: "user-1", recovery_email: null, username: "syn" },
        });
      }
      if (request.pathname === "/agent-connections") {
        return jsonResponse([
          {
            account_label: "fi**rst@exa**.com",
            authorization: null,
            availability_status: "active",
            created_at: "2026-09-09T11:45:00Z",
            failure_message: null,
            id: "8c4b1408-a1f1-4f70-853f-2fd0916c2e25",
            plan: "Plus",
            provider: "claude",
            status: "connected",
            updated_at: "2026-09-09T11:45:00Z",
          },
          {
            account_label: "se**ond@exa**.com",
            authorization: null,
            availability_status: "active",
            created_at: "2026-09-09T11:46:00Z",
            failure_message: null,
            id: "9d5c2519-b2f2-4f81-9640-3ae2027d3f36",
            plan: "K12",
            provider: "claude",
            status: "connected",
            updated_at: "2026-09-09T11:46:00Z",
          },
        ]);
      }
      return jsonResponse([]);
    });

    const user = userEvent.setup();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Connect Agent" }),
      ).toBeEnabled(),
    );
    await user.click(screen.getByRole("button", { name: "Connect Agent" }));
    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        expect.objectContaining({
          url: expect.stringContaining("/agent-connections"),
        }),
        undefined,
      ),
    );
    expect(screen.getByRole("button", { name: "Claude" })).toBeEnabled();
    expect(screen.queryByText(/\d+ connected/)).not.toBeInTheDocument();
  });
});
