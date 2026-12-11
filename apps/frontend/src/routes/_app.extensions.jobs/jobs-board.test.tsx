import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import WorkspaceShellSessionContext from "@/components/workspace-shell/workspace-shell-session-context";
import { jobsService } from "@/services/jobs/jobs-service";
import type {
  Job,
  JobFilters,
  JobList,
  JobQuery,
} from "@/services/jobs/jobs-types";

import JobsBoard from "./jobs-board";

vi.mock("@/services/jobs/jobs-service", () => ({
  jobsService: {
    filters: vi.fn(),
    importJobs: vi.fn(),
    list: vi.fn(),
    queryKey: ["jobs"],
  },
}));

const list = vi.mocked(jobsService.list);
const filters = vi.mocked(jobsService.filters);

function job(overrides: Partial<Job>): Job {
  return {
    company: "Acme",
    experience: "2-4 years",
    firstSeenAt: "2026-12-01T10:00:00Z",
    id: "1",
    location: "HN",
    postedOn: "2026-11-29",
    role: "Backend",
    salary: "30 - 40 triệu",
    salaryLevel: "30 - 50 triệu",
    source: "careerviet",
    title: "Senior Rust Developer",
    url: "https://careerviet.vn/job/1",
    workModel: "",
    ...overrides,
  };
}

function page(items: Job[], total = items.length, pageNumber = 1): JobList {
  return { items, page: pageNumber, pageSize: 50, total };
}

/** A time this many minutes ago, so what the page says about it does not depend on the day the test runs. */
function minutesAgo(minutes: number) {
  return new Date(Date.now() - minutes * 60_000).toISOString();
}

const FILTERS: JobFilters = {
  locations: [
    { count: 2, value: "HN" },
    { count: 1, value: "United States" },
  ],
  roles: [
    { count: 2, value: "Backend" },
    { count: 1, value: "Frontend" },
  ],
  salaryLevels: [{ count: 2, value: "30 - 50 triệu" }],
  sources: [
    {
      jobs: 0,
      lastOkAt: null,
      message: "blocked from servers",
      ranAt: minutesAgo(20),
      source: "itviec",
      status: "blocked",
    },
    {
      jobs: 0,
      lastOkAt: minutesAgo(300),
      message: "blocked from servers",
      ranAt: minutesAgo(20),
      source: "topcv",
      status: "blocked",
    },
    {
      jobs: 2,
      lastOkAt: minutesAgo(40),
      message: "",
      ranAt: minutesAgo(40),
      source: "careerviet",
      status: "ok",
    },
    {
      jobs: 1,
      lastOkAt: minutesAgo(100),
      message: "no job cards appeared",
      ranAt: minutesAgo(30),
      source: "jobfound",
      status: "empty",
    },
  ],
  updatedAt: minutesAgo(30),
  workModels: [{ count: 1, value: "Remote" }],
};

function Where() {
  return <p data-testid="where">{useLocation().search}</p>;
}

function renderBoard(url = "/extensions/jobs") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  // A visitor who is not signed in: the page is for everyone, the two buttons are the owner's.
  return render(
    <QueryClientProvider client={client}>
      <WorkspaceShellSessionContext.Provider
        value={{
          openAuth: vi.fn(),
          signOut: vi.fn(),
          status: "guest",
          user: null,
        }}
      >
        <TooltipProvider>
          <MemoryRouter initialEntries={[url]}>
            <JobsBoard />

            <Where />
          </MemoryRouter>
        </TooltipProvider>
      </WorkspaceShellSessionContext.Provider>
    </QueryClientProvider>,
  );
}

/** Open a filter's popover, as a person does before picking a tag in it. */
async function openFilter(
  user: ReturnType<typeof userEvent.setup>,
  name: RegExp,
) {
  await user.click(await screen.findByRole("button", { name }));
}

function lastQuery(): JobQuery {
  return list.mock.calls.at(-1)![0];
}

function follows(first: HTMLElement, second: HTMLElement) {
  return Boolean(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  filters.mockResolvedValue(FILTERS);
  list.mockResolvedValue(
    page([
      job({}),
      job({
        company: "Globex",
        id: "2",
        location: "United States",
        role: "Frontend",
        salary: "$100K/yr - $110K/yr",
        source: "jobfound",
        title: "Sustainment Engineer",
        url: "https://jobfound.org/job/a",
        workModel: "Remote",
      }),
    ]),
  );
});

describe("JobsBoard", () => {
  it("shows a breadcrumb back to the extensions, then what the page is", async () => {
    renderBoard();

    const crumbs = screen.getByRole("navigation", { name: "breadcrumb" });

    expect(
      within(crumbs).getByRole("link", { name: "Extensions" }),
    ).toHaveAttribute("href", "/extensions");
    expect(within(crumbs).getByText("Jobs")).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByText(/IT jobs collected every hour/)).toBeVisible();

    await screen.findByRole("link", { name: "Senior Rust Developer" });
  });

  it("starts the breadcrumb at Extensions, with one arrow between it and the page", async () => {
    renderBoard();

    const crumbs = screen.getByRole("navigation", { name: "breadcrumb" });

    expect(crumbs.querySelector("ol")?.firstElementChild).toHaveAttribute(
      "data-slot",
      "breadcrumb-item",
    );
    expect(
      crumbs.querySelectorAll('[data-slot="breadcrumb-separator"]'),
    ).toHaveLength(1);

    await screen.findByRole("link", { name: "Senior Rust Developer" });
  });

  it("opens a popover as wide as its tags and not wider", async () => {
    const user = userEvent.setup();
    renderBoard();

    await openFilter(user, /^Role/);

    const popover = await screen.findByRole("dialog");
    expect(popover).toHaveClass("w-fit");
    expect(popover).not.toHaveClass("w-72", "w-80");
  });

  it("cuts a tag that is too long and keeps its whole text for the tooltip", async () => {
    const user = userEvent.setup();
    const place =
      "A very long place name that no tag should ever be as wide as";
    filters.mockResolvedValue({
      ...FILTERS,
      locations: [{ count: 3, value: place }],
    });
    renderBoard();

    await openFilter(user, /^Location/);

    const tag = await screen.findByRole("button", { name: new RegExp(place) });
    expect(tag).toHaveAttribute("title", place);
    expect(within(tag).getByText(place)).toHaveClass("truncate");
  });

  it("keeps the filters in one sticky row, each a button that opens its tags", async () => {
    renderBoard();

    const source = await screen.findByRole("button", { name: /^Source/ });
    const bar = source.closest<HTMLElement>("div.sticky");

    expect(bar).not.toBeNull();
    for (const name of [
      /^Source/,
      /^Role/,
      /^Location/,
      /^Work model/,
      /^Salary/,
      /^Posted/,
    ]) {
      expect(within(bar!).getByRole("button", { name })).toBeVisible();
    }
    // the tags are not on the page until a filter is opened
    expect(screen.queryByRole("button", { name: /CareerViet/ })).toBeNull();
  });

  it("shows six placeholders while the filters load, as many as the buttons that replace them", async () => {
    let arrive: (value: JobFilters) => void = () => {};
    filters.mockReturnValue(
      new Promise<JobFilters>((resolve) => {
        arrive = resolve;
      }),
    );
    const { container } = renderBoard();
    const placeholders = () =>
      container.querySelectorAll('div.sticky [data-slot="skeleton"]');

    expect(placeholders()).toHaveLength(6);

    arrive(FILTERS);

    await screen.findByRole("button", { name: /^Source/ });
    expect(placeholders()).toHaveLength(0);
  });

  it("puts the search under the filters and the count above the list", async () => {
    renderBoard();

    const search = await screen.findByRole("searchbox", {
      name: "Search jobs by title or company",
    });
    const filtersRow = await screen.findByRole("button", { name: /^Source/ });
    const count = await screen.findByText(/updated 30 minutes ago/);
    const table = screen.getByRole("table");

    expect(follows(filtersRow, search)).toBe(true);
    expect(follows(search, count)).toBe(true);
    expect(follows(count, table)).toBe(true);
    expect(count).toHaveTextContent("2 jobs");
  });

  it("lists the jobs, each title opening the job on its own site", async () => {
    renderBoard();

    const link = await screen.findByRole("link", {
      name: "Senior Rust Developer",
    });

    expect(link).toHaveAttribute("href", "https://careerviet.vn/job/1");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
    expect(screen.getByText("Acme · Backend")).toBeVisible();
    expect(screen.getByText("Showing 1–2 of 2")).toBeVisible();
  });

  it("asks for the newest month first when the address says nothing", async () => {
    renderBoard();

    await screen.findByRole("link", { name: "Senior Rust Developer" });

    expect(lastQuery()).toMatchObject({
      days: 30,
      descending: true,
      page: 1,
      sort: "posted",
      sources: [],
    });
  });

  it("offers only the sources that have jobs, in words a visitor uses", async () => {
    const user = userEvent.setup();
    renderBoard();

    await openFilter(user, /^Source/);

    const careerviet = await screen.findByRole("button", {
      name: /CareerViet/,
    });
    expect(careerviet).toBeEnabled();
    expect(careerviet).toHaveTextContent("2");
    expect(careerviet).toHaveAttribute(
      "title",
      expect.stringMatching(/^Updated 40 minutes ago\.$/),
    );
    expect(screen.getByRole("button", { name: /Jobfound/ })).toBeEnabled();

    // a source nobody has read, and a source whose site blocks the crawler, are not choices at all
    for (const name of [
      /ITviec/,
      /TopCV/,
      /Indeed/,
      /Startup\.jobs/,
      /Topicus/,
    ]) {
      expect(screen.queryByRole("button", { name })).toBeNull();
    }
    // and nothing on the page speaks of what the crawler could not do
    expect(document.body).not.toHaveTextContent(
      /blocked|not read yet|problem|challenge|crawler could not/i,
    );
  });

  it("has no Source button when no source has a job", async () => {
    filters.mockResolvedValue({
      ...FILTERS,
      sources: FILTERS.sources.map((source) => ({ ...source, jobs: 0 })),
    });
    renderBoard();

    await screen.findByRole("button", { name: /^Role/ });

    expect(screen.queryByRole("button", { name: /^Source/ })).toBeNull();
  });

  it("filters through the address: a tag switches on, the list is asked again, and the button counts what is picked", async () => {
    const user = userEvent.setup();
    renderBoard();

    await openFilter(user, /^Source/);
    await user.click(await screen.findByRole("button", { name: /CareerViet/ }));

    await waitFor(() => expect(lastQuery().sources).toEqual(["careerviet"]));
    expect(screen.getByTestId("where")).toHaveTextContent("source=careerviet");
    expect(screen.getByRole("button", { name: /CareerViet/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: /^Source ?1/ })).toBeVisible();

    await openFilter(user, /^Role/);
    await user.click(await screen.findByRole("button", { name: /Frontend/ }));

    await waitFor(() => expect(lastQuery().roles).toEqual(["Frontend"]));
    expect(lastQuery().sources).toEqual(["careerviet"]);
  });

  it("offers what the sources picked have, and drops a pick they do not have", async () => {
    const user = userEvent.setup();
    // CareerViet has jobs in HN and every role; Jobfound's only job is a Frontend one in the United States
    filters.mockImplementation(async (sources = []) =>
      sources.includes("jobfound")
        ? {
            ...FILTERS,
            locations: [{ count: 1, value: "United States" }],
            roles: [{ count: 1, value: "Frontend" }],
            workModels: [],
          }
        : FILTERS,
    );
    renderBoard("/extensions/jobs?role=Backend&location=HN");

    await screen.findByRole("link", { name: "Senior Rust Developer" });
    expect(filters).toHaveBeenLastCalledWith([]);

    await openFilter(user, /^Source/);
    await user.click(await screen.findByRole("button", { name: /Jobfound/ }));

    // the filters are asked again for that source, and what it has not is dropped from the address
    await waitFor(() => expect(filters).toHaveBeenLastCalledWith(["jobfound"]));
    await waitFor(() =>
      expect(screen.getByTestId("where")).toHaveTextContent(
        /^\?source=jobfound$/,
      ),
    );
    expect(lastQuery()).toMatchObject({
      locations: [],
      roles: [],
      sources: ["jobfound"],
    });
    expect(screen.queryByRole("button", { name: /^Work model/ })).toBeNull();

    await openFilter(user, /^Role/);
    expect(
      await screen.findByRole("button", { name: /Frontend/ }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: /Backend/ })).toBeNull();
  });

  it("keeps the picks the sources have", async () => {
    filters.mockResolvedValue(FILTERS);
    renderBoard("/extensions/jobs?source=careerviet&role=Frontend&page=2");

    await screen.findByRole("link", { name: "Senior Rust Developer" });

    expect(screen.getByTestId("where")).toHaveTextContent(
      "?source=careerviet&role=Frontend&page=2",
    );
  });

  it("opens from an address that already holds filters", async () => {
    renderBoard(
      "/extensions/jobs?source=jobfound&role=Frontend&days=7&sort=salary&order=asc",
    );

    await screen.findByRole("link", { name: "Senior Rust Developer" });

    expect(lastQuery()).toMatchObject({
      days: 7,
      descending: false,
      roles: ["Frontend"],
      sort: "salary",
      sources: ["jobfound"],
    });
    expect(screen.getByRole("button", { name: /^Source ?1/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /^Role ?1/ })).toBeVisible();
    expect(
      screen.getByRole("button", { name: /^Posted: 7 days/ }),
    ).toBeVisible();
  });

  it("picks how far back to look from the posted filter", async () => {
    const user = userEvent.setup();
    renderBoard();

    await openFilter(user, /^Posted: 30 days/);
    expect(
      await screen.findByRole("button", { name: "30 days" }),
    ).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: "Any time" }));

    await waitFor(() => expect(lastQuery().days).toBe(0));
    expect(screen.getByTestId("where")).toHaveTextContent("days=0");
    expect(
      screen.getByRole("button", { name: /^Posted: any time/ }),
    ).toBeVisible();
  });

  it("sorts by a column heading, the other way on a second click", async () => {
    const user = userEvent.setup();
    renderBoard();

    const posted = await screen.findByRole("columnheader", { name: /Posted/ });
    expect(posted).toHaveAttribute("aria-sort", "descending");

    await user.click(within(posted).getByRole("button"));
    await waitFor(() =>
      expect(lastQuery()).toMatchObject({ descending: false, sort: "posted" }),
    );

    await user.click(
      within(screen.getByRole("columnheader", { name: /Salary/ })).getByRole(
        "button",
      ),
    );
    await waitFor(() =>
      expect(lastQuery()).toMatchObject({ descending: true, sort: "salary" }),
    );
    expect(
      screen.getByRole("columnheader", { name: /Salary/ }),
    ).toHaveAttribute("aria-sort", "descending");
  });

  it("searches after a pause in typing", async () => {
    const user = userEvent.setup();
    renderBoard();

    await user.type(
      await screen.findByRole("searchbox", {
        name: "Search jobs by title or company",
      }),
      "react",
    );

    await waitFor(() => expect(lastQuery().search).toBe("react"));
    expect(screen.getByTestId("where")).toHaveTextContent("q=react");
    expect(
      list.mock.calls.filter(([query]) => query.search === "r"),
    ).toHaveLength(0);
  });

  it("goes to the next page of a long list", async () => {
    const user = userEvent.setup();
    list.mockResolvedValue(page([job({})], 120, 1));
    renderBoard();

    expect(await screen.findByText("Showing 1–1 of 120")).toBeVisible();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => expect(lastQuery().page).toBe(2));
    expect(screen.getByTestId("where")).toHaveTextContent("page=2");
  });

  it("says so when no job matches, and clears the filters from there", async () => {
    const user = userEvent.setup();
    list.mockResolvedValue(page([]));
    renderBoard("/extensions/jobs?source=careerviet&days=7");

    expect(
      await screen.findByText("No jobs match these filters."),
    ).toBeVisible();

    await user.click(
      screen.getAllByRole("button", { name: "Clear filters" })[0],
    );

    await waitFor(() =>
      expect(screen.getByTestId("where")).toHaveTextContent(/^$/),
    );
    expect(lastQuery()).toMatchObject({ days: 30, sources: [] });
  });

  it("says the list is empty when nothing was ever collected", async () => {
    list.mockResolvedValue(page([]));
    renderBoard();

    expect(
      await screen.findByText(/No jobs have been collected yet/),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: "Clear filters" })).toBeNull();
  });

  it("offers the first page when the address names a page that does not exist", async () => {
    const user = userEvent.setup();
    list.mockResolvedValue(page([], 3, 9));
    renderBoard("/extensions/jobs?page=9");

    expect(await screen.findByText("That page does not exist.")).toBeVisible();

    await user.click(
      screen.getByRole("button", { name: "Go to the first page" }),
    );

    await waitFor(() => expect(lastQuery().page).toBe(1));
  });

  it("shows the API's message when the jobs cannot be loaded, and tries again", async () => {
    const user = userEvent.setup();
    list.mockRejectedValueOnce(new Error("The jobs could not be loaded."));
    renderBoard();

    expect(
      await screen.findByText("The jobs could not be loaded."),
    ).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(
      await screen.findByRole("link", { name: "Senior Rust Developer" }),
    ).toBeVisible();
  });

  it("still lists the jobs when the filters cannot be loaded", async () => {
    filters.mockRejectedValue(new Error("no filters"));
    renderBoard();

    expect(
      await screen.findByRole("link", { name: "Senior Rust Developer" }),
    ).toBeVisible();
    expect(
      await screen.findByText(/The filters could not be loaded/),
    ).toBeVisible();
  });
});
