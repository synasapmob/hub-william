/** One job a crawler run read, as the Jobs page lists it. */
export interface Job {
  id: string;
  /** The crawler's name for the site: `careerviet`, `jobfound` and so on. */
  source: string;
  /** The group the title falls in (`Frontend`, `Backend`, ...), empty when none. */
  role: string;
  title: string;
  company: string;
  location: string;
  /** `Remote` or `Hybrid`, empty when the site does not say. */
  workModel: string;
  /** The salary as the site wrote it, empty when there is none. */
  salary: string;
  /** The band the salary filter offers, such as `10 - 20 triệu`. */
  salaryLevel: string;
  experience: string;
  /** The job's page on its own site. */
  url: string;
  /** The day it was posted, `YYYY-MM-DD`, when the site gives it. */
  postedOn: string | null;
  firstSeenAt: string;
}

export interface JobList {
  items: Job[];
  /** How many jobs match, over every page. */
  total: number;
  page: number;
  pageSize: number;
}

export interface JobFilterValue {
  value: string;
  count: number;
}

/** How the latest run of one source went. */
export interface JobSourceStatus {
  source: string;
  /** `ok`, `blocked`, `challenge`, `empty`, `crashed`, `error`, `unreadable` or `not_found`. */
  status: string;
  message: string;
  /** Jobs of this source that are listed now. */
  jobs: number;
  ranAt: string;
  lastOkAt: string | null;
}

/** What the filters can offer, counted over the jobs that are listed. */
export interface JobFilters {
  sources: JobSourceStatus[];
  roles: JobFilterValue[];
  locations: JobFilterValue[];
  workModels: JobFilterValue[];
  salaryLevels: JobFilterValue[];
  /** When a run last wrote anything. */
  updatedAt: string | null;
}

export type JobSort = "posted" | "salary" | "experience" | "company" | "title";

/** Everything that decides which jobs a page shows. An empty list means "any". */
export interface JobQuery {
  search: string;
  sources: string[];
  roles: string[];
  locations: string[];
  workModels: string[];
  salaryLevels: string[];
  /** Posted in the last this many days; 0 for every date. */
  days: number;
  sort: JobSort;
  descending: boolean;
  /** From 1. */
  page: number;
}

/**
 * The one account that may import jobs and start a scan. The API checks the same name on
 * every call; the page uses it only to say, in a tooltip, why a button does nothing.
 */
export const JOBS_OWNER_USERNAME = "synasapmob";

export type JobScanState = "idle" | "requested" | "running";

/** Whether a scan of every source is waiting for the crawler or running. */
export interface JobScan {
  state: JobScanState;
  /** What asked for the scan that is waiting or running: the button (`manual`) or the hour (`hourly`). */
  kind: "manual" | "hourly" | null;
  requestedAt: string | null;
  startedAt: string | null;
  /** When the last scan that worked ended. */
  lastFinishedAt: string | null;
  /** When the button may be pressed again, while it may not be. */
  nextManualAt: string | null;
}

/** One job of a `jobs.csv` or `jobs.json` of the job crawler tool, as the import takes it. */
export interface JobImportRow {
  /** The crawler's name for the site: `itviec`, `careerviet` and so on. */
  source: string;
  title: string;
  url: string;
  company: string;
  location: string;
  /** The location groups: `United States`, `HN`, `Europe`, ... */
  places: string[];
  role: string;
  workModel: string;
  salary: string;
  salaryLevel: string;
  salaryAmount: number | null;
  experience: string;
  experienceYears: number | null;
  /** `YYYY-MM-DD`. */
  postedOn: string | null;
}

export interface JobImportResult {
  /** Jobs that were not listed and are now. */
  added: number;
  /** Jobs that were already listed and were refreshed, not added twice. */
  updated: number;
  /** Rows left out: no title or address, a site the page does not know, or a repeat in the file. */
  skipped: number;
}
