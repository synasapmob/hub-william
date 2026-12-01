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
