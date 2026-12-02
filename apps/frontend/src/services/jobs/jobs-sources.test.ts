import { describe, expect, it } from "vitest";

import { sourceLabel, sourceTags } from "./jobs-sources";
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

describe("sourceLabel", () => {
  it("uses the name a person knows, and the crawler's own word for a new source", () => {
    expect(sourceLabel("startupjobs")).toBe("Startup.jobs");
    expect(sourceLabel("careerviet")).toBe("CareerViet");
    expect(sourceLabel("employmenthero")).toBe("Employment Hero");
    expect(sourceLabel("brandnew")).toBe("brandnew");
  });
});

describe("sourceTags", () => {
  it("has a tag for each source that has jobs, with its name and its count", () => {
    const tags = sourceTags(
      [status({ jobs: 100 }), status({ jobs: 45, source: "jobfound" })],
      ago,
    );

    expect(tags).toEqual([
      {
        jobs: 100,
        label: "CareerViet",
        note: "Updated 5 minutes ago.",
        value: "careerviet",
      },
      {
        jobs: 45,
        label: "Jobfound",
        note: "Updated 5 minutes ago.",
        value: "jobfound",
      },
    ]);
  });

  it("leaves out a source with no job, whether its site blocks the crawler or it was not read", () => {
    const tags = sourceTags(
      [
        status({ jobs: 3 }),
        status({
          jobs: 0,
          lastOkAt: null,
          message: "blocked from servers",
          source: "topcv",
          status: "blocked",
        }),
        status({ jobs: 0, source: "itviec", status: "challenge" }),
        status({ jobs: 0, source: "jobfound", status: "empty" }),
        status({ jobs: 0, source: "axon" }),
      ],
      ago,
    );

    expect(tags.map((tag) => tag.value)).toEqual(["careerviet"]);
  });

  it("names no problem to a visitor: a source with jobs is listed the same whatever its latest run said", () => {
    const tags = sourceTags(
      [
        status({
          jobs: 7,
          message: "no job cards appeared",
          source: "jobfound",
          status: "empty",
        }),
        status({ jobs: 2, source: "topcv", status: "blocked" }),
      ],
      ago,
    );

    expect(tags.map((tag) => tag.label)).toEqual(["TopCV", "Jobfound"]);
    for (const tag of tags) {
      expect(JSON.stringify(tag)).not.toMatch(/block|problem|empty|not read/i);
    }
  });

  it("says when a source was last read, from the run that read it without a problem and else from its latest run", () => {
    const [read, reRun] = sourceTags(
      [
        status({ jobs: 1, source: "itviec" }),
        status({ jobs: 1, lastOkAt: null, source: "topcv" }),
      ],
      ago,
    );

    expect(read.note).toBe("Updated 5 minutes ago.");
    expect(reRun.note).toBe("Updated 5 minutes ago.");
  });

  it("lists them in the order of the Tools page, and a source the page has not heard of last", () => {
    const tags = sourceTags(
      [
        status({ source: "brandnew" }),
        status({ source: "jobfound" }),
        status({ source: "careerviet" }),
        status({ source: "another" }),
        status({ source: "itviec" }),
      ],
      ago,
    );

    expect(tags.map((tag) => tag.value)).toEqual([
      "itviec",
      "careerviet",
      "jobfound",
      "another",
      "brandnew",
    ]);
    expect(tags.at(-1)?.label).toBe("brandnew");
  });

  it("is empty when nothing has been read", () => {
    expect(sourceTags([], ago)).toEqual([]);
  });
});
