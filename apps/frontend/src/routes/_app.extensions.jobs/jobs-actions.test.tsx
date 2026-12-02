import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSessionContext, {
  type WorkspaceSessionContextValue,
} from "@/components/workspace-shell/workspace-shell-session-context";
import { jobsService } from "@/services/jobs/jobs-service";
import type { JobScan } from "@/services/jobs/jobs-types";

import JobsActions from "./jobs-actions";

vi.mock("@/services/jobs/jobs-service", () => ({
  jobsService: {
    importJobs: vi.fn(),
    queryKey: ["jobs"],
    scan: vi.fn(),
    startScan: vi.fn(),
  },
}));
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

const scan = vi.mocked(jobsService.scan);
const startScan = vi.mocked(jobsService.startScan);
const importJobs = vi.mocked(jobsService.importJobs);

const IDLE: JobScan = {
  kind: null,
  lastFinishedAt: null,
  requestedAt: null,
  startedAt: null,
  state: "idle",
};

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

/** What the tooltip of a button says, read the way a person does: by pointing at the button. */
async function hint(user: ReturnType<typeof userEvent.setup>, name: RegExp) {
  const button = await screen.findByRole("button", { name });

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
  scan.mockResolvedValue(IDLE);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("JobsActions: who may press the buttons", () => {
  it("tells a visitor who is not signed in to log in, and a click opens the login", async () => {
    const user = userEvent.setup();
    const { openAuth } = renderActions(GUEST);

    expect(await hint(user, /^Import/)).toBe("Log in to import jobs.");
    expect(await hint(user, /^Scan/)).toBe("Log in to scan jobs.");

    await user.click(screen.getByRole("button", { name: /^Import/ }));
    await user.click(screen.getByRole("button", { name: /^Scan/ }));

    expect(openAuth).toHaveBeenCalledTimes(2);
    expect(scan).not.toHaveBeenCalled();
    expect(startScan).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /^Scan/ })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("waits for the session before it says anything about the visitor", async () => {
    const user = userEvent.setup();
    renderActions(LOADING);

    expect(await hint(user, /^Import/)).toBe("Checking your session…");
    expect(await hint(user, /^Scan/)).toBe("Checking your session…");
  });

  it("tells anyone else who is signed in that only the owner can, and does nothing when pressed", async () => {
    const user = userEvent.setup();
    const { openAuth } = renderActions(signedIn("ann"));

    expect(await hint(user, /^Import/)).toBe("Only the owner can import jobs.");
    expect(await hint(user, /^Scan/)).toBe("Only the owner can scan jobs.");

    await user.click(screen.getByRole("button", { name: /^Import/ }));
    await user.click(screen.getByRole("button", { name: /^Scan/ }));

    expect(openAuth).not.toHaveBeenCalled();
    expect(scan).not.toHaveBeenCalled(); // the status is the owner's too: nobody else asks for it
    expect(startScan).not.toHaveBeenCalled();
    expect(importJobs).not.toHaveBeenCalled();
  });

  it("works for the owner, and a name that only looks like the owner's is not the owner", async () => {
    renderActions(signedIn("synasapmob2"));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Scan/ })).toHaveAttribute(
        "aria-disabled",
        "true",
      ),
    );
    expect(scan).not.toHaveBeenCalled();
  });
});

describe("JobsActions: Scan", () => {
  it("asks for a scan, says the crawler picks it up, and shows that it waits", async () => {
    const user = userEvent.setup();
    startScan.mockResolvedValue({
      ...IDLE,
      kind: "manual",
      requestedAt: new Date().toISOString(),
      state: "requested",
    });
    renderActions(OWNER);

    expect(await hint(user, /^Scan/)).toMatch(/^Scan every source now\./);

    await user.click(screen.getByRole("button", { name: /^Scan/ }));

    expect(startScan).toHaveBeenCalledTimes(1);
    expect(toast.success).toHaveBeenCalledWith("Scan requested", {
      description: "The crawler starts it within 5 minutes.",
    });

    const waiting = await screen.findByRole("button", { name: /^Requested/ });

    expect(waiting).toHaveAttribute("aria-disabled", "true");

    await user.click(waiting);

    expect(startScan).toHaveBeenCalledTimes(1);
    expect(await hint(user, /^Requested/)).toMatch(
      /^Scan requested just now\. The crawler looks for requests every 5 minutes/,
    );
  });

  it("says when a request has waited longer than the crawler's look, so nobody is picking it up", async () => {
    const user = userEvent.setup();
    scan.mockResolvedValue({
      ...IDLE,
      kind: "manual",
      requestedAt: new Date(Date.now() - 12 * 60_000).toISOString(),
      state: "requested",
    });
    renderActions(OWNER);

    expect(await hint(user, /^Requested/)).toMatch(
      /^Requested 12 minutes ago, and no crawler has picked it up\./,
    );
  });

  it("does not say a scan finished when the request was dropped, and says the crawler may not be running", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const reloaded = vi.fn();

    try {
      scan
        .mockResolvedValueOnce({
          ...IDLE,
          kind: "manual",
          requestedAt: new Date().toISOString(),
          state: "requested",
        })
        .mockResolvedValue(IDLE); // nothing finished: "the last one that worked" did not move
      const { client } = renderActions(OWNER);
      vi.spyOn(client, "invalidateQueries").mockImplementation(reloaded);

      await screen.findByRole("button", { name: /^Requested/ });

      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_100);
      });

      expect(
        await screen.findByRole("button", { name: /^Scan$/ }),
      ).toHaveAttribute("aria-disabled", "false");
      expect(toast.error).toHaveBeenCalledWith("The scan did not finish", {
        description:
          "The crawler did not pick the request up, or stopped before it was over. Is the crawler running?",
      });
      expect(toast.success).not.toHaveBeenCalled();
      expect(reloaded).toHaveBeenCalledWith({ queryKey: ["jobs"] });
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows a scan that is running, whoever started it, and does not start another", async () => {
    const user = userEvent.setup();
    scan.mockResolvedValue({
      ...IDLE,
      kind: "hourly",
      startedAt: new Date(Date.now() - 3 * 60_000).toISOString(),
      state: "running",
    });
    renderActions(OWNER);

    const running = await screen.findByRole("button", { name: /^Scanning/ });

    await user.click(running);

    expect(startScan).not.toHaveBeenCalled();
    expect(await hint(user, /^Scanning/)).toBe(
      "The hourly scan is running (started 3 minutes ago).",
    );
  });

  it("asks again while a scan runs, and when it is over says so and loads the list again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const finished = vi.fn();

    try {
      scan
        .mockResolvedValueOnce({
          ...IDLE,
          kind: "manual",
          startedAt: new Date().toISOString(),
          state: "running",
        })
        .mockResolvedValue({
          ...IDLE,
          lastFinishedAt: new Date().toISOString(),
        });
      const { client } = renderActions(OWNER);
      vi.spyOn(client, "invalidateQueries").mockImplementation(finished);

      await screen.findByRole("button", { name: /^Scanning/ });
      expect(toast.success).not.toHaveBeenCalled();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_100);
      });

      expect(
        await screen.findByRole("button", { name: /^Scan$/ }),
      ).toHaveAttribute("aria-disabled", "false");
      expect(toast.success).toHaveBeenCalledWith("Scan finished", {
        description: "The list shows what it read.",
      });
      expect(finished).toHaveBeenCalledWith({ queryKey: ["jobs"] });
    } finally {
      vi.useRealTimers();
    }
  });

  it("says what the API said when it limits the presses, and the button stays ready", async () => {
    const user = userEvent.setup();
    startScan.mockRejectedValue(
      new Error("Too many requests. Try again in 20 seconds."),
    );
    renderActions(OWNER);

    await user.click(await screen.findByRole("button", { name: /^Scan/ }));

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "Too many requests. Try again in 20 seconds.",
      ),
    );
    expect(screen.getByRole("button", { name: /^Scan/ })).toHaveAttribute(
      "aria-disabled",
      "false",
    );
  });

  it("shows the answer of the API when it refuses the request", async () => {
    const user = userEvent.setup();
    startScan.mockRejectedValue(
      new Error("A scan is already waiting or running."),
    );
    renderActions(OWNER);

    await user.click(await screen.findByRole("button", { name: /^Scan/ }));

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "A scan is already waiting or running.",
      ),
    );
  });
});

describe("JobsActions: Import", () => {
  it("sends the jobs of the file, says how many were new and how many were left out", async () => {
    const user = userEvent.setup();
    importJobs.mockResolvedValue({ added: 1, skipped: 0, updated: 1 });
    renderActions(OWNER);

    expect(await hint(user, /^Import/)).toMatch(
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
});
