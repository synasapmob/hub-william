import createClient, { type Client } from "openapi-fetch";

import type { components, paths } from "@/services/api/api.generated";

import type {
  Job,
  JobFilters,
  JobImportResult,
  JobImportRow,
  JobList,
  JobQuery,
  JobScan,
} from "./jobs-types";

type ApiJob = components["schemas"]["JobListing"];
type ApiJobFilters = components["schemas"]["JobFilters"];
type ApiJobList = components["schemas"]["JobList"];
type ApiJobScan = components["schemas"]["JobScanStatus"];
type ApiImportJob = components["schemas"]["ImportJob"];
type ErrorResponse = components["schemas"]["ErrorResponse"];

/** Jobs sent in one request. The API takes 10 000 and 8 MB; a file is sent in pieces of this size. */
export const JOBS_IMPORT_BATCH = 4000;

/** Requests the API takes from one account for an import in a minute. */
const JOBS_IMPORT_REQUESTS_A_MINUTE = 3;

/** The most jobs one import sends: a bigger file would run out of requests half way and be left half imported. */
export const JOBS_IMPORT_MAX_ROWS =
  JOBS_IMPORT_BATCH * JOBS_IMPORT_REQUESTS_A_MINUTE;

const OWNER_UNAVAILABLE =
  "The jobs service is unavailable. Try again in a moment.";

/** Jobs on a page. The API takes up to 100; this is a screenful. */
export const JOBS_PAGE_SIZE = 50;

export class JobsServiceError extends Error {}

function jobsError(error?: ErrorResponse) {
  return new JobsServiceError(
    error?.message ?? "The jobs could not be loaded. Try again in a moment.",
  );
}

function jobFromApi(value: ApiJob): Job {
  return {
    company: value.company,
    experience: value.experience,
    firstSeenAt: value.first_seen_at,
    id: value.id,
    location: value.location,
    postedOn: value.posted_on ?? null,
    role: value.role,
    salary: value.salary,
    salaryLevel: value.salary_level,
    source: value.source,
    title: value.title,
    url: value.url,
    workModel: value.work_model,
  };
}

function listFromApi(value: ApiJobList): JobList {
  return {
    items: value.items.map(jobFromApi),
    page: value.page,
    pageSize: value.page_size,
    total: value.total,
  };
}

function filtersFromApi(value: ApiJobFilters): JobFilters {
  return {
    locations: value.locations,
    roles: value.roles,
    salaryLevels: value.salary_levels,
    sources: value.sources.map((source) => ({
      jobs: source.jobs,
      lastOkAt: source.last_ok_at ?? null,
      message: source.message,
      ranAt: source.ran_at,
      source: source.source,
      status: source.status,
    })),
    updatedAt: value.updated_at ?? null,
    workModels: value.work_models,
  };
}

function scanFromApi(value: ApiJobScan): JobScan {
  return {
    kind:
      value.kind === "manual" || value.kind === "hourly" ? value.kind : null,
    lastFinishedAt: value.last_finished_at ?? null,
    requestedAt: value.requested_at ?? null,
    startedAt: value.started_at ?? null,
    state:
      value.state === "requested" || value.state === "running"
        ? value.state
        : "idle",
  };
}

function importJobFromRow(row: JobImportRow): ApiImportJob {
  return {
    company: row.company,
    experience: row.experience,
    experience_years: row.experienceYears,
    location: row.location,
    places: row.places,
    posted_on: row.postedOn,
    role: row.role,
    salary: row.salary,
    salary_amount: row.salaryAmount,
    salary_level: row.salaryLevel,
    source: row.source,
    title: row.title,
    url: row.url,
    work_model: row.workModel,
  };
}

/** A filter with several values is one parameter joined with `|`, because a place may hold a comma. */
function joined(values: string[]) {
  return values.length > 0 ? values.join("|") : undefined;
}

/**
 * Reads the jobs the crawler collects. The reads are open to everyone, so no
 * session is involved; importing a file and scanning are the owner's, and go
 * with the session cookie.
 */
class JobsService {
  readonly baseUrl: string;

  readonly queryKey = ["jobs"] as const;

  private readonly client: Client<paths>;

  private readonly ownerClient: Client<paths>;

  constructor() {
    this.baseUrl = (
      import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8080"
    ).replace(/\/$/, "");

    this.client = createClient<paths>({
      baseUrl: this.baseUrl,
      fetch: (...args) => globalThis.fetch(...args),
    });
    this.ownerClient = createClient<paths>({
      baseUrl: this.baseUrl,
      credentials: "include",
      fetch: (...args) => globalThis.fetch(...args),
    });
  }

  /**
   * Let service errors through and replace any other failure, such as a
   * network error, with the unavailable message.
   */
  private async guard<T>(run: () => Promise<T>): Promise<T> {
    try {
      return await run();
    } catch (error) {
      if (error instanceof JobsServiceError) throw error;

      throw new JobsServiceError(OWNER_UNAVAILABLE);
    }
  }

  /**
   * List one page of the jobs that match a query
   */
  async list(query: JobQuery): Promise<JobList> {
    const result = await this.client.GET("/jobs", {
      params: {
        query: {
          days: query.days,
          location: joined(query.locations),
          order: query.descending ? "desc" : "asc",
          page: query.page,
          page_size: JOBS_PAGE_SIZE,
          q: query.search.trim() || undefined,
          role: joined(query.roles),
          salary_level: joined(query.salaryLevels),
          sort: query.sort,
          source: joined(query.sources),
          work_model: joined(query.workModels),
        },
      },
    });

    if (!result.data) throw jobsError(result.error);

    return listFromApi(result.data);
  }

  /**
   * List what each filter can offer, and how the latest run of every source went
   */
  async filters(): Promise<JobFilters> {
    const result = await this.client.GET("/jobs/filters");

    if (!result.data) throw jobsError(result.error);

    return filtersFromApi(result.data);
  }

  /**
   * Say whether a scan is waiting for the crawler or running (the owner only)
   */
  async scan(): Promise<JobScan> {
    return this.guard(async () => {
      const result = await this.ownerClient.GET("/jobs/scan");

      if (!result.data) throw jobsError(result.error);

      return scanFromApi(result.data);
    });
  }

  /**
   * Ask for a scan of every source now (the owner only). The crawler looks
   * every few minutes and starts it then.
   */
  async startScan(): Promise<JobScan> {
    return this.guard(async () => {
      const result = await this.ownerClient.POST("/jobs/scan");

      if (!result.data) throw jobsError(result.error);

      return scanFromApi(result.data);
    });
  }

  /**
   * Add the jobs of a file of the owner's own run. A big file goes in pieces;
   * a piece that is sent again does no harm, because a job is told apart by
   * its address and title.
   */
  async importJobs(rows: JobImportRow[]): Promise<JobImportResult> {
    return this.guard(async () => {
      if (rows.length > JOBS_IMPORT_MAX_ROWS) {
        throw new JobsServiceError(
          `This file has more than ${JOBS_IMPORT_MAX_ROWS} jobs. Import it in parts, such as one run of a few sites at a time.`,
        );
      }

      const total: JobImportResult = { added: 0, skipped: 0, updated: 0 };

      for (let from = 0; from < rows.length; from += JOBS_IMPORT_BATCH) {
        const result = await this.ownerClient.POST("/jobs/import", {
          body: {
            jobs: rows
              .slice(from, from + JOBS_IMPORT_BATCH)
              .map(importJobFromRow),
          },
        });

        if (!result.data) throw jobsError(result.error);

        total.added += result.data.added;
        total.skipped += result.data.skipped;
        total.updated += result.data.updated;
      }

      return total;
    });
  }
}

export const jobsService = new JobsService();
