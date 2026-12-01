import { JOB_CRAWLER_SITES } from "@/utils/utils.job-crawler-command";

import type { JobSourceStatus } from "./jobs-types";

/**
 * Sources the crawler cannot read from a server. Their sites ask the server's
 * browser for a human check or block it (tested from Railway on 2026-12-01), so
 * their jobs only arrive when the crawler runs on a person's Mac.
 */
export const JOB_SOURCES_BLOCKED_ON_SERVER: readonly string[] = [
  "itviec",
  "topcv",
  "indeed",
  "startupjobs",
];

/**
 * How a source stands:
 * - `live`: its latest run was read without a problem;
 * - `problem`: its latest run found a problem, such as a page that crashed;
 * - `blocked`: the site blocks the crawler, now or always on a server;
 * - `waiting`: no run has read it yet.
 */
export type JobSourceState = "live" | "problem" | "blocked" | "waiting";

export interface JobSourceTag {
  value: string;
  label: string;
  state: JobSourceState;
  /** Jobs of this source that are listed now. */
  jobs: number;
  /** What the person may want to know, as a tooltip. */
  note: string;
}

/** The name a person knows a source by: ITviec, Startup.jobs, ...; the crawler's own word when it is new. */
export function sourceLabel(source: string) {
  return (
    JOB_CRAWLER_SITES.find((site) => site.value === source)?.label ?? source
  );
}

function tagFor(
  value: string,
  status: JobSourceStatus | undefined,
  ago: (iso: string | null) => string,
): JobSourceTag {
  const label = sourceLabel(value);

  if (!status) {
    return JOB_SOURCES_BLOCKED_ON_SERVER.includes(value)
      ? {
          jobs: 0,
          label,
          note: `${label} blocks the server's browser, so its jobs are not collected here.`,
          state: "blocked",
          value,
        }
      : {
          jobs: 0,
          label,
          note: `${label} has not been read yet.`,
          state: "waiting",
          value,
        };
  }

  if (status.status === "ok") {
    return {
      jobs: status.jobs,
      label,
      note: `Read ${ago(status.lastOkAt)}.`,
      state: "live",
      value,
    };
  }

  const blocked = status.status === "blocked" || status.status === "challenge";

  return {
    jobs: status.jobs,
    label,
    note: `${blocked ? `${label} blocked the crawler` : `The latest read of ${label} had a problem`} ${ago(status.ranAt)}${
      status.message ? `: ${status.message}` : ""
    }. Last read without a problem: ${ago(status.lastOkAt)}.`,
    state: blocked ? "blocked" : "problem",
    value,
  };
}

/**
 * One tag for every source the crawler knows, in the order the Tools page lists
 * them, and then any source the API reports that this page has not heard of.
 */
export function sourceTags(
  statuses: readonly JobSourceStatus[],
  ago: (iso: string | null) => string,
) {
  const known = JOB_CRAWLER_SITES.map((site) => site.value);
  const unknown = statuses
    .map((status) => status.source)
    .filter((source) => !known.includes(source));

  return [...known, ...unknown].map((value) =>
    tagFor(
      value,
      statuses.find((status) => status.source === value),
      ago,
    ),
  );
}
