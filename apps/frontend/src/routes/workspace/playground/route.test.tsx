import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSessionContext, {
  type WorkspaceSessionContextValue,
} from "@/components/workspace-shell/workspace-shell-session-context";
import { agentService } from "@/services/agent/agent-service";
import { organizationsService } from "@/services/organizations/organizations-service";
import playgroundSpeechPreload from "@/services/playground/playground-speech-preload";
import createQueryClient from "@/utils/utils.query-client";

import PlaygroundRoute from "./route";

const guest: WorkspaceSessionContextValue = {
  openAuth: vi.fn(),
  signOut: vi.fn(),
  status: "guest",
  user: null,
};

const signedIn: WorkspaceSessionContextValue = {
  ...guest,
  status: "authenticated",
  user: { id: "user-1", username: "minh" },
} as WorkspaceSessionContextValue;

function renderRoute(session: WorkspaceSessionContextValue, url: string) {
  render(
    <MemoryRouter initialEntries={[url]}>
      <QueryClientProvider client={createQueryClient()}>
        <WorkspaceShellSessionContext.Provider value={session}>
          <TooltipProvider>
            <PlaygroundRoute />
          </TooltipProvider>
        </WorkspaceShellSessionContext.Provider>
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

function trigger(name: string) {
  return screen.getByRole("combobox", { name });
}

beforeEach(() => {
  vi.spyOn(playgroundSpeechPreload, "preload").mockReturnValue(() => {});
  vi.spyOn(organizationsService, "list").mockResolvedValue([]);
});

afterEach(() => vi.restoreAllMocks());

describe("PlaygroundRoute setup", () => {
  it.each(["/playground", "/playground?organization=org-1"])(
    "tells a guest at %s to log in",
    (url) => {
      const listPools = vi.spyOn(agentService, "listPools");
      renderRoute(guest, url);

      for (const name of ["Provider", "Account", "Model"]) {
        expect(trigger(name)).toHaveTextContent("Must log in");
        expect(trigger(name)).toBeDisabled();
      }
      expect(listPools).not.toHaveBeenCalled();
    },
  );

  it("tells a signed-in user without accounts that they have no agents", async () => {
    vi.spyOn(agentService, "listPools").mockResolvedValue([]);
    renderRoute(signedIn, "/playground");

    expect(trigger("Provider")).toHaveTextContent("Loading providers…");
    await waitFor(() =>
      expect(trigger("Provider")).toHaveTextContent("Don't have agents"),
    );
    for (const name of ["Account", "Model"])
      expect(trigger(name)).toHaveTextContent("Don't have agents");
    for (const name of ["Provider", "Account", "Model"])
      expect(trigger(name)).toBeDisabled();
  });

  it("does not claim there are no agents when the list fails to load", async () => {
    vi.spyOn(agentService, "listPools").mockRejectedValue(new Error("offline"));
    renderRoute(signedIn, "/playground");

    expect(await screen.findByRole("alert")).toHaveTextContent("offline");
    expect(screen.queryByText("Don't have agents")).toBeNull();
  });
});
