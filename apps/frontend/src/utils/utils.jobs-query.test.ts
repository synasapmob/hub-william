import { describe, expect, it } from "vitest";

import type { JobFilters } from "@/services/jobs/jobs-types";

import {
  JOBS_INITIAL_QUERY,
  defaultDescending,
  hasFilters,
  jobQueryFromParams,
  jobQueryToParams,
  offeredOnly,
  sortedBy,
  toggledValue,
  withFilters,
} from "./utils.jobs-query";

describe("jobQueryFromParams", () => {
  it("reads a plain address as every job of the last 30 days, newest first", () => {
    expect(jobQueryFromParams(new URLSearchParams())).toEqual(
      JOBS_INITIAL_QUERY,
    );
  });

  it("reads each filter, a repeated name as a list", () => {
    const query = jobQueryFromParams(
      new URLSearchParams(
        "q=%20react%20&source=careerviet&source=jobfound&role=Frontend&location=Bethesda%2C%20MD&work_model=Remote&salary_level=Over%20100%20tri%E1%BB%87u&days=0&sort=salary&order=asc&page=3",
      ),
    );

    expect(query).toEqual({
      days: 0,
      descending: false,
      locations: ["Bethesda, MD"],
      page: 3,
      roles: ["Frontend"],
      salaryLevels: ["Over 100 triệu"],
      search: "react",
      sort: "salary",
      sources: ["careerviet", "jobfound"],
      workModels: ["Remote"],
    });
  });

  it("falls back to the default for a value that is not one of the choices", () => {
    const query = jobQueryFromParams(
      new URLSearchParams("sort=url&order=sideways&days=45&page=-2"),
    );

    expect(query).toMatchObject({
      days: 30,
      descending: true,
      page: 1,
      sort: "posted",
    });
    expect(jobQueryFromParams(new URLSearchParams("page=abc")).page).toBe(1);
  });

  it("starts a name at A and everything else at the greatest", () => {
    expect(
      jobQueryFromParams(new URLSearchParams("sort=company")).descending,
    ).toBe(false);
    expect(
      jobQueryFromParams(new URLSearchParams("sort=salary")).descending,
    ).toBe(true);
    expect(defaultDescending("title")).toBe(false);
    expect(defaultDescending("experience")).toBe(true);
  });

  it("drops a value that is repeated or blank and keeps at most twenty", () => {
    const names = Array.from({ length: 30 }, (_, index) => `role=r${index}`);
    const query = jobQueryFromParams(
      new URLSearchParams(`source=a&source=a&source=%20&${names.join("&")}`),
    );

    expect(query.sources).toEqual(["a"]);
    expect(query.roles).toHaveLength(20);
  });
});

describe("jobQueryToParams", () => {
  it("writes a plain page as an empty address", () => {
    expect(jobQueryToParams(JOBS_INITIAL_QUERY).toString()).toBe("");
  });

  it("writes only what is not the default, and reads back what it wrote", () => {
    const query = {
      ...JOBS_INITIAL_QUERY,
      days: 7,
      descending: false,
      locations: ["HN", "Bethesda, MD"],
      page: 2,
      search: "rust",
      sort: "experience" as const,
      sources: ["jobfound"],
    };

    const params = jobQueryToParams(query);

    expect(params.get("q")).toBe("rust");
    expect(params.getAll("location")).toEqual(["HN", "Bethesda, MD"]);
    expect(params.get("days")).toBe("7");
    expect(params.get("sort")).toBe("experience");
    expect(params.get("order")).toBe("asc");
    expect(params.get("page")).toBe("2");
    expect(params.has("role")).toBe(false);
    expect(jobQueryFromParams(params)).toEqual(query);
  });

  it("leaves the order out when it is the sort's own", () => {
    const params = jobQueryToParams({
      ...JOBS_INITIAL_QUERY,
      descending: false,
      sort: "company",
    });

    expect(params.get("sort")).toBe("company");
    expect(params.has("order")).toBe(false);
  });
});

describe("changing the query", () => {
  it("switches a value on and off, in the order it was picked", () => {
    expect(toggledValue(["a"], "b")).toEqual(["a", "b"]);
    expect(toggledValue(["a", "b"], "a")).toEqual(["b"]);
  });

  it("goes back to the first page whenever the filters change", () => {
    const later = { ...JOBS_INITIAL_QUERY, page: 4 };

    expect(withFilters(later, { roles: ["Backend"] })).toMatchObject({
      page: 1,
      roles: ["Backend"],
    });
  });

  it("sorts a column the other way when it is sorted already, and by its own direction otherwise", () => {
    const newest = JOBS_INITIAL_QUERY;
    const oldest = sortedBy(newest, "posted");
    const byCompany = sortedBy(oldest, "company");

    expect(oldest).toMatchObject({ descending: false, sort: "posted" });
    expect(sortedBy(oldest, "posted")).toMatchObject({ descending: true });
    expect(byCompany).toMatchObject({ descending: false, sort: "company" });
    expect(sortedBy(byCompany, "salary")).toMatchObject({
      descending: true,
      sort: "salary",
    });
    expect(sortedBy({ ...newest, page: 5 }, "salary").page).toBe(1);
  });

  it("says whether anything but the default is picked", () => {
    expect(hasFilters(JOBS_INITIAL_QUERY)).toBe(false);
    expect(hasFilters({ ...JOBS_INITIAL_QUERY, search: "  " })).toBe(false);
    expect(hasFilters({ ...JOBS_INITIAL_QUERY, search: "go" })).toBe(true);
    expect(hasFilters({ ...JOBS_INITIAL_QUERY, days: 0 })).toBe(true);
    expect(hasFilters({ ...JOBS_INITIAL_QUERY, workModels: ["Remote"] })).toBe(
      true,
    );
    expect(hasFilters({ ...JOBS_INITIAL_QUERY, sort: "salary", page: 2 })).toBe(
      false,
    );
  });
});

describe("offeredOnly", () => {
  const filters: JobFilters = {
    locations: [{ count: 1, value: "HCM" }],
    roles: [{ count: 1, value: "Product Owner" }],
    salaryLevels: [],
    sources: [],
    updatedAt: null,
    workModels: [],
  };

  it("drops the picks the filters do not offer, because they could only match nothing, and starts from the first page", () => {
    const query = {
      ...JOBS_INITIAL_QUERY,
      locations: ["HN", "HCM"],
      page: 3,
      roles: ["Frontend"],
      workModels: ["Remote"],
    };

    expect(offeredOnly(query, filters)).toEqual({
      ...query,
      locations: ["HCM"],
      page: 1,
      roles: [],
      workModels: [],
    });
  });

  it("is the same query, not a copy, when everything picked is offered", () => {
    const query = {
      ...JOBS_INITIAL_QUERY,
      locations: ["HCM"],
      page: 3,
      roles: ["Product Owner"],
    };

    expect(offeredOnly(query, filters)).toBe(query);
    expect(offeredOnly(JOBS_INITIAL_QUERY, filters)).toBe(JOBS_INITIAL_QUERY);
  });
});
