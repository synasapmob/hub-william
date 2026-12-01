import { describe, expect, it } from "vitest";

import {
  JOB_SOURCES_BLOCKED_ON_SERVER,
  sourceLabel,
  sourceTags,
} from "./jobs-sources";
import type { JobSourceStatus } from "./jobs-types";

const ago = (iso: string | null) => (iso ? "5 minutes ago" : "not yet");

function status(overrides: Partial<JobSourceStatus>): JobSourceStatus {
  return {
    jobs: 10,
    lastOkAt: "2026-12-01T10:00:00Z",
    message: "",
    ranAt: "2026-12-01T10:00:00Z",
    source: "careerviet",
    status: "ok",
    ...overrides,
  };
}

const tagOf = (tags: ReturnType<typeof sourceTags>, value: string) =>
  tags.find((tag) => tag.value === value)!;

describe("sourceLabel", () => {
  it("uses the name a person knows, and the crawler's own word for a new source", () => {
    expect(sourceLabel("startupjobs")).toBe("Startup.jobs");
    expect(sourceLabel("careerviet")).toBe("CareerViet");
    expect(sourceLabel("brandnew")).toBe("brandnew");
  });
});

describe("sourceTags", () => {
  it("has a tag for every source the crawler knows, whether or not a run has read it", () => {
    const tags = sourceTags([], ago);

    expect(tags.map((tag) => tag.value)).toEqual(
      expect.arrayContaining([
        "itviec",
        "topcv",
        "careerviet",
        "indeed",
        "startupjobs",
        "jobfound",
        "axon",
      ]),
    );
    expect(tags.every((tag) => tag.jobs === 0)).toBe(true);
  });

  it("labels the sites that block a server's browser as blocked before any run, and the others as waiting", () => {
    const tags = sourceTags([], ago);

    for (const value of JOB_SOURCES_BLOCKED_ON_SERVER) {
      expect(tagOf(tags, value).state).toBe("blocked");
    }
    expect(tagOf(tags, "careerviet").state).toBe("waiting");
    expect(tagOf(tags, "itviec").note).toContain("blocks the server's browser");
  });

  it("shows a source whose latest run was read without a problem as live, with its jobs", () => {
    const tag = tagOf(
      sourceTags([status({ jobs: 100, source: "careerviet" })], ago),
      "careerviet",
    );

    expect(tag).toMatchObject({ jobs: 100, state: "live" });
    expect(tag.note).toBe("Read 5 minutes ago.");
  });

  it("shows a run that found a problem as a problem and a blocked or challenged one as blocked, keeping the jobs it still has", () => {
    const tags = sourceTags(
      [
        status({
          jobs: 7,
          message: "no job cards appeared",
          source: "jobfound",
          status: "empty",
        }),
        status({
          jobs: 0,
          lastOkAt: null,
          message: "the site blocked this browser",
          source: "topcv",
          status: "blocked",
        }),
        status({ jobs: 3, source: "indeed", status: "challenge" }),
      ],
      ago,
    );

    expect(tagOf(tags, "jobfound")).toMatchObject({
      jobs: 7,
      state: "problem",
    });
    expect(tagOf(tags, "jobfound").note).toContain("no job cards appeared");
    expect(tagOf(tags, "topcv")).toMatchObject({ jobs: 0, state: "blocked" });
    expect(tagOf(tags, "topcv").note).toContain(
      "Last read without a problem: not yet",
    );
    expect(tagOf(tags, "indeed")).toMatchObject({ jobs: 3, state: "blocked" });
  });

  it("lets a run override the static guess: a site that works from a server is live even if it was guessed blocked", () => {
    const tag = tagOf(
      sourceTags([status({ jobs: 12, source: "startupjobs" })], ago),
      "startupjobs",
    );

    expect(tag.state).toBe("live");
  });

  it("adds a tag for a source the page has not heard of, after the known ones", () => {
    const tags = sourceTags([status({ source: "brandnew" })], ago);

    expect(tags.at(-1)).toMatchObject({
      label: "brandnew",
      state: "live",
      value: "brandnew",
    });
  });
});
