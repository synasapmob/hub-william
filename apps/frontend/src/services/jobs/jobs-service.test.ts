import { afterEach, describe, expect, it, vi } from "vitest";

import { JOBS_PAGE_SIZE, jobsService, JobsServiceError } from "./jobs-service";
import type { JobQuery } from "./jobs-types";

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
