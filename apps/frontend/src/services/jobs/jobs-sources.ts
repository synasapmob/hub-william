import { JOB_CRAWLER_SITES } from "@/utils/utils.job-crawler-command";

import type { JobSourceStatus } from "./jobs-types";

/** The name a person knows a source by: ITviec, Startup.jobs, ...; the crawler's own word when it is new. */
export function sourceLabel(source: string) {
  return (
    JOB_CRAWLER_SITES.find((site) => site.value === source)?.label ?? source
  );
}

export interface JobSourceTag {
  value: string;
  label: string;
  /** Jobs of this source that are listed now. */
  jobs: number;
  /** When it was last read, for a tooltip. */
  note: string;
}

/**
 * The sources a visitor can pick: the ones that have jobs listed, in the order
 * the Tools page lists them, then any the page has not heard of by name.
 *
 * A source with no job is left out, whether nobody has read it yet or its site
 * blocks the crawler: the page is for people looking for a job, and what the
 * crawler could not read is for whoever runs it, who finds it in the database
 * (`job_source_runs`) and in the answer of `GET /jobs/filters`.
 */
export function sourceTags(
  statuses: readonly JobSourceStatus[],
  ago: (iso: string | null) => string,
): JobSourceTag[] {
  const known = JOB_CRAWLER_SITES.map((site) => site.value);
  const rank = (source: string) => {
    const index = known.indexOf(source);

    return index === -1 ? known.length : index;
  };

  return statuses
    .filter((status) => status.jobs > 0)
    .sort(
      (a, b) =>
        rank(a.source) - rank(b.source) || a.source.localeCompare(b.source),
    )
    .map((status) => ({
      jobs: status.jobs,
      label: sourceLabel(status.source),
      note: `Updated ${ago(status.lastOkAt ?? status.ranAt)}.`,
      value: status.source,
    }));
}
