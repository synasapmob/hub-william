import createClient, { type Client } from "openapi-fetch";

import type { components, paths } from "@/services/api/api.generated";

import type { Job, JobFilters, JobList, JobQuery } from "./jobs-types";

type ApiJob = components["schemas"]["JobListing"];
type ApiJobFilters = components["schemas"]["JobFilters"];
type ApiJobList = components["schemas"]["JobList"];
type ErrorResponse = components["schemas"]["ErrorResponse"];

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

/** A filter with several values is one parameter joined with `|`, because a place may hold a comma. */
function joined(values: string[]) {
  return values.length > 0 ? values.join("|") : undefined;
}

/**
 * Reads the jobs the crawler collects. The reads are open to everyone, so no
 * session is involved.
 */
class JobsService {
  readonly baseUrl: string;

  readonly queryKey = ["jobs"] as const;

  private readonly client: Client<paths>;

  constructor() {
    this.baseUrl = (
      import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8080"
    ).replace(/\/$/, "");

    this.client = createClient<paths>({
      baseUrl: this.baseUrl,
      fetch: (...args) => globalThis.fetch(...args),
    });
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
}

export const jobsService = new JobsService();
