import { afterEach, describe, expect, it, vi } from "vitest";

import {
  JOBS_IMPORT_BATCH,
  JOBS_IMPORT_MAX_ROWS,
  JOBS_PAGE_SIZE,
  jobsService,
  JobsServiceError,
} from "./jobs-service";
import type { JobImportRow, JobQuery } from "./jobs-types";

afterEach(() => {
  vi.unstubAllGlobals();
});

const anyJobs: JobQuery = {
  days: 30,
  descending: true,
  locations: [],
  page: 1,
  roles: [],
  salaryLevels: [],
  search: "",
  sort: "posted",
  sources: [],
  workModels: [],
};

function stubFetch(body: unknown, status = 200) {
  const requests: Request[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      requests.push(request);

      return Response.json(body, { status });
    }),
  );

  return requests;
}

describe("jobsService.list", () => {
  it("asks only for what was picked, joining several values with a bar", async () => {
    const requests = stubFetch({ items: [], page: 2, page_size: 50, total: 0 });

    await jobsService.list({
      ...anyJobs,
      days: 0,
      descending: false,
      locations: ["Bethesda, MD", "HN"],
      page: 2,
      roles: ["Frontend"],
      search: "  react native ",
      sort: "salary",
      sources: ["careerviet", "jobfound"],
      workModels: ["Remote"],
    });

    const url = new URL(requests[0].url);
    expect(url.pathname).toBe("/jobs");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      days: "0",
      location: "Bethesda, MD|HN",
      order: "asc",
      page: "2",
      page_size: String(JOBS_PAGE_SIZE),
      q: "react native",
      role: "Frontend",
      sort: "salary",
      source: "careerviet|jobfound",
      work_model: "Remote",
    });
  });

  it("leaves a filter out when nothing is picked in it", async () => {
    const requests = stubFetch({ items: [], page: 1, page_size: 50, total: 0 });

    await jobsService.list(anyJobs);

    const names = [...new URL(requests[0].url).searchParams.keys()];
    expect(names.sort()).toEqual([
      "days",
      "order",
      "page",
      "page_size",
      "sort",
    ]);
  });

  it("returns the jobs in the shape the page uses", async () => {
    stubFetch({
      items: [
        {
          company: "Acme",
          experience: "2-4 years",
          first_seen_at: "2026-12-01T10:00:00Z",
          id: "11111111-1111-4111-8111-111111111111",
          location: "HN",
          posted_on: "2026-11-29",
          role: "Backend",
          salary: "30 - 40 triệu",
          salary_level: "30 - 50 triệu",
          source: "careerviet",
          title: "Rust Developer",
          url: "https://careerviet.vn/job/1",
          work_model: "",
        },
      ],
      page: 1,
      page_size: 50,
      total: 322,
    });

    const list = await jobsService.list(anyJobs);

    expect(list).toMatchObject({ page: 1, pageSize: 50, total: 322 });
    expect(list.items[0]).toEqual({
      company: "Acme",
      experience: "2-4 years",
      firstSeenAt: "2026-12-01T10:00:00Z",
      id: "11111111-1111-4111-8111-111111111111",
      location: "HN",
      postedOn: "2026-11-29",
      role: "Backend",
      salary: "30 - 40 triệu",
      salaryLevel: "30 - 50 triệu",
      source: "careerviet",
      title: "Rust Developer",
      url: "https://careerviet.vn/job/1",
      workModel: "",
    });
  });

  it("raises the API's own message when the request is refused", async () => {
    stubFetch(
      { code: "validation_error", message: "sort must be posted, salary." },
      422,
    );

    await expect(jobsService.list(anyJobs)).rejects.toThrow(
      new JobsServiceError("sort must be posted, salary."),
    );
  });
});

describe("jobsService.filters", () => {
  it("returns the filter lists and how each source's latest run went", async () => {
    stubFetch({
      locations: [{ count: 3, value: "HN" }],
      roles: [{ count: 2, value: "Backend" }],
      salary_levels: [],
      sources: [
        {
          jobs: 100,
          last_ok_at: "2026-12-01T10:00:00Z",
          message: "",
          ran_at: "2026-12-01T10:00:00Z",
          source: "careerviet",
          status: "ok",
        },
        {
          jobs: 0,
          last_ok_at: null,
          message: "the site blocked this browser",
          ran_at: "2026-12-01T10:05:00Z",
          source: "topcv",
          status: "blocked",
        },
      ],
      updated_at: "2026-12-01T10:05:00Z",
      work_models: [{ count: 1, value: "Remote" }],
    });

    const filters = await jobsService.filters();

    expect(filters.roles).toEqual([{ count: 2, value: "Backend" }]);
    expect(filters.workModels).toEqual([{ count: 1, value: "Remote" }]);
    expect(filters.updatedAt).toBe("2026-12-01T10:05:00Z");
    expect(filters.sources[1]).toEqual({
      jobs: 0,
      lastOkAt: null,
      message: "the site blocked this browser",
      ranAt: "2026-12-01T10:05:00Z",
      source: "topcv",
      status: "blocked",
    });
  });

  it("raises an error when the API has no answer", async () => {
    stubFetch({ code: "internal", message: "Something went wrong." }, 500);

    await expect(jobsService.filters()).rejects.toThrow(JobsServiceError);
  });
});

const row: JobImportRow = {
  company: "Acme",
  experience: "",
  experienceYears: null,
  location: "HN",
  places: ["HN"],
  postedOn: "2026-11-29",
  role: "Backend",
  salary: "",
  salaryAmount: null,
  salaryLevel: "",
  source: "itviec",
  title: "Rust Developer",
  url: "https://itviec.com/jobs/1",
  workModel: "",
};

describe("jobsService.scan and startScan", () => {
  it("asks with the session cookie and reads the answer", async () => {
    const requests = stubFetch({
      kind: "manual",
      last_finished_at: "2026-12-02T09:00:00Z",
      requested_at: "2026-12-02T10:00:00Z",
      started_at: "2026-12-02T10:01:00Z",
      state: "running",
    });

    const scan = await jobsService.scan();

    expect(requests[0].method).toBe("GET");
    expect(new URL(requests[0].url).pathname).toBe("/jobs/scan");
    expect(requests[0].credentials).toBe("include");
    expect(scan).toEqual({
      kind: "manual",
      lastFinishedAt: "2026-12-02T09:00:00Z",
      requestedAt: "2026-12-02T10:00:00Z",
      startedAt: "2026-12-02T10:01:00Z",
      state: "running",
    });
  });

  it("takes a state or a kind it does not know as idle and none", async () => {
    stubFetch({ kind: "robot", state: "paused" });

    expect(await jobsService.scan()).toMatchObject({
      kind: null,
      state: "idle",
    });
  });

  it("asks for a scan with a POST and the session cookie", async () => {
    const requests = stubFetch({ kind: "manual", state: "requested" }, 202);

    const scan = await jobsService.startScan();

    expect(requests[0].method).toBe("POST");
    expect(new URL(requests[0].url).pathname).toBe("/jobs/scan");
    expect(requests[0].credentials).toBe("include");
    expect(scan.state).toBe("requested");
  });

  it("says what the API said when it refuses, and one thing when it cannot be reached", async () => {
    stubFetch(
      {
        code: "forbidden",
        message: "You do not have permission to perform this action.",
      },
      403,
    );

    await expect(jobsService.startScan()).rejects.toThrow(
      new JobsServiceError(
        "You do not have permission to perform this action.",
      ),
    );

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))),
    );

    await expect(jobsService.scan()).rejects.toThrow(
      new JobsServiceError(
        "The jobs service is unavailable. Try again in a moment.",
      ),
    );
  });
});

describe("jobsService.importJobs", () => {
  it("sends the rows in the API's own words, with the session cookie", async () => {
    const requests = stubFetch({ added: 1, skipped: 0, updated: 0 });

    const result = await jobsService.importJobs([row]);

    expect(requests[0].method).toBe("POST");
    expect(new URL(requests[0].url).pathname).toBe("/jobs/import");
    expect(requests[0].credentials).toBe("include");
    expect(await requests[0].json()).toEqual({
      jobs: [
        {
          company: "Acme",
          experience: "",
          experience_years: null,
          location: "HN",
          places: ["HN"],
          posted_on: "2026-11-29",
          role: "Backend",
          salary: "",
          salary_amount: null,
          salary_level: "",
          source: "itviec",
          title: "Rust Developer",
          url: "https://itviec.com/jobs/1",
          work_model: "",
        },
      ],
    });
    expect(result).toEqual({ added: 1, skipped: 0, updated: 0 });
  });

  it("sends a big file in pieces and adds up what each piece did", async () => {
    const requests = stubFetch({ added: 1, skipped: 2, updated: 3 });
    const rows = Array.from({ length: JOBS_IMPORT_BATCH * 2 + 5 }, (_, at) => ({
      ...row,
      url: `https://itviec.com/jobs/${at}`,
    }));

    const result = await jobsService.importJobs(rows);

    expect(requests).toHaveLength(3);
    expect(
      (await Promise.all(requests.map((request) => request.json()))).map(
        (body) => body.jobs.length,
      ),
    ).toEqual([JOBS_IMPORT_BATCH, JOBS_IMPORT_BATCH, 5]);
    expect(result).toEqual({ added: 3, skipped: 6, updated: 9 });
  });

  it("refuses a file that would need more requests than the API takes a minute, before it sends any", async () => {
    const requests = stubFetch({ added: 0, skipped: 0, updated: 0 });
    const rows = Array.from({ length: JOBS_IMPORT_MAX_ROWS + 1 }, (_, at) => ({
      ...row,
      url: `https://itviec.com/jobs/${at}`,
    }));

    await expect(jobsService.importJobs(rows)).rejects.toThrow(
      /^This file has more than 12000 jobs\./,
    );
    expect(requests).toHaveLength(0);
    // the biggest file allowed goes in exactly 3 requests
    const full = await jobsService.importJobs(
      rows.slice(0, JOBS_IMPORT_MAX_ROWS),
    );

    expect(full).toEqual({ added: 0, skipped: 0, updated: 0 });
    expect(requests).toHaveLength(3);
  });

  it("stops at the first piece the API refuses and says why", async () => {
    stubFetch(
      {
        code: "validation_error",
        message: "An import carries between 1 and 10000 jobs.",
      },
      422,
    );

    await expect(jobsService.importJobs([row])).rejects.toThrow(
      "An import carries between 1 and 10000 jobs.",
    );
  });
});
