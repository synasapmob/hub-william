import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSessionContext, {
  type WorkspaceSessionContextValue,
} from "@/components/workspace-shell/workspace-shell-session-context";
import { jobsService } from "@/services/jobs/jobs-service";

import JobsActions from "./jobs-actions";

vi.mock("@/services/jobs/jobs-service", () => ({
  jobsService: { importJobs: vi.fn(), queryKey: ["jobs"] },
}));
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

const importJobs = vi.mocked(jobsService.importJobs);

type Session = Pick<WorkspaceSessionContextValue, "status" | "user">;

const GUEST: Session = { status: "guest", user: null };
const LOADING: Session = { status: "loading", user: null };

function signedIn(username: string): Session {
  return {
    status: "authenticated",
    user: {
      id: "11111111-1111-4111-8111-111111111111",
      recoveryEmail: null,
      username,
    },
  };
}

const OWNER = signedIn("synasapmob");

function renderActions(session: Session) {
  const openAuth = vi.fn();
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  render(
    <QueryClientProvider client={client}>
      <WorkspaceShellSessionContext.Provider
        value={{ openAuth, signOut: vi.fn(), ...session }}
      >
        <TooltipProvider>
          <JobsActions />
        </TooltipProvider>
      </WorkspaceShellSessionContext.Provider>
    </QueryClientProvider>,
  );

  return { client, openAuth };
}

/** What the tooltip of the button says, read the way a person does: by pointing at it. */
async function hint(user: ReturnType<typeof userEvent.setup>) {
  const button = await screen.findByRole("button", { name: /^Import/ });

  // Leave and enter again: a click leaves the pointer on the button, and a pointer that never entered opens nothing.
  await user.unhover(button);
  await user.hover(button);
  const tooltip = await screen.findByRole("tooltip");
  const text = tooltip.textContent;

  // A tooltip stays open while the pointer may still move onto it; Escape closes it, as it does for a keyboard user.
  await user.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("tooltip")).toBeNull());

  return text;
}

function upload(content: string, name = "jobs.csv") {
  return userEvent
    .setup()
    .upload(
      screen.getByLabelText("Jobs file to import"),
      new File([content], name, { type: "text/csv" }),
    );
}

const CSV = [
  "source,role,title,company,location,salary,experience,work_model,posted,url",
  "ITviec,Backend,Rust Developer,Acme,HN,,,,Created at 29-11-2026,https://itviec.com/a",
  "TopCV,,PHP Developer,Globex,HCM,,,,,https://topcv.vn/b",
  "Nowhere,,Unknown,,HN,,,,,https://nowhere.test/c",
].join("\n");

beforeEach(() => {
  vi.clearAllMocks();
  // JSDOM has no layout observer, which a tooltip measures itself with.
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
  vi.unstubAllGlobals();
});

describe("JobsActions: who may press Import", () => {
  it("tells a visitor who is not signed in to log in, and a click opens the login", async () => {
    const user = userEvent.setup();
    const { openAuth } = renderActions(GUEST);

    expect(await hint(user)).toBe("Log in to import jobs.");

    await user.click(screen.getByRole("button", { name: /^Import/ }));

    expect(openAuth).toHaveBeenCalledTimes(1);
    expect(importJobs).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /^Import/ })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("waits for the session before it says anything about the visitor", async () => {
    const user = userEvent.setup();
    renderActions(LOADING);

    expect(await hint(user)).toBe("Checking your session…");
  });

  it("tells anyone else who is signed in that only the owner can, and does nothing when pressed", async () => {
    const user = userEvent.setup();
    const { openAuth } = renderActions(signedIn("ann"));

    expect(await hint(user)).toBe("Only the owner can import jobs.");

    await user.click(screen.getByRole("button", { name: /^Import/ }));

    expect(openAuth).not.toHaveBeenCalled();
    expect(importJobs).not.toHaveBeenCalled();
  });

  it("works for the owner", async () => {
    renderActions(OWNER);

    expect(
      await screen.findByRole("button", { name: /^Import/ }),
    ).toHaveAttribute("aria-disabled", "false");
  });

  it("does not take a name that only looks like the owner's for the owner", async () => {
    const user = userEvent.setup();
    renderActions(signedIn("synasapmob2"));

    expect(await hint(user)).toBe("Only the owner can import jobs.");
  });
});

describe("JobsActions: Import", () => {
  it("sends the jobs of the file, says how many were new and how many were left out", async () => {
    const user = userEvent.setup();
    importJobs.mockResolvedValue({ added: 1, skipped: 0, updated: 1 });
    renderActions(OWNER);

    expect(await hint(user)).toMatch(
      /^Add the jobs of a jobs\.csv or jobs\.json from your own run\./,
    );

    await upload(CSV);

    await waitFor(() => expect(importJobs).toHaveBeenCalledTimes(1));
    expect(
      importJobs.mock.calls[0][0].map((row) => [row.source, row.title]),
    ).toEqual([
      ["itviec", "Rust Developer"],
      ["topcv", "PHP Developer"],
    ]);
    // the row of a site the page does not know was left out before it was sent
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith("Imported 2 jobs", {
        description: "1 new · 1 already listed, refreshed · 1 left out",
      }),
    );
  });

  it("loads the list again after an import", async () => {
    importJobs.mockResolvedValue({ added: 2, skipped: 0, updated: 0 });
    const { client } = renderActions(OWNER);
    const reloaded = vi.spyOn(client, "invalidateQueries");

    await upload(CSV);

    await waitFor(() =>
      expect(reloaded).toHaveBeenCalledWith({ queryKey: ["jobs"] }),
    );
  });

  it("says what is wrong with a file that is not the tool's, and sends nothing", async () => {
    renderActions(OWNER);

    await upload("name,age\nann,3", "people.csv");

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "This file has no title and url columns. Pick the jobs.csv or jobs.json the job crawler tool wrote.",
      ),
    );
    expect(importJobs).not.toHaveBeenCalled();
  });

  it("shows the answer of the API when it refuses the file", async () => {
    importJobs.mockRejectedValue(
      new Error("An import carries between 1 and 10000 jobs."),
    );
    renderActions(OWNER);

    await upload(CSV);

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "An import carries between 1 and 10000 jobs.",
      ),
    );
  });

  it("shows the answer of the API when it limits the imports", async () => {
    importJobs.mockRejectedValue(
      new Error("Too many requests. Try again in 20 seconds."),
    );
    renderActions(OWNER);

    await upload(CSV);

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "Too many requests. Try again in 20 seconds.",
      ),
    );
    expect(screen.getByRole("button", { name: /^Import/ })).toHaveAttribute(
      "aria-disabled",
      "false",
    );
  });
});
