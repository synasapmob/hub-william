import type {
  JobFilters,
  JobFilterValue,
  JobQuery,
  JobSort,
} from "@/services/jobs/jobs-types";

/** Posted in the last this many days when the address says nothing, as the crawler tool does. */
export const JOBS_DEFAULT_DAYS = 30;

/** The choices for "posted in the last": days, and 0 for every date. */
export const JOBS_DAY_CHOICES = [7, 14, 30, 90, 0] as const;

const JOB_SORTS: readonly JobSort[] = [
  "posted",
  "salary",
  "experience",
  "company",
  "title",
];

const MAX_VALUES = 20;

/** Nothing picked: every job from the last 30 days, newest first. */
export const JOBS_INITIAL_QUERY: JobQuery = {
  days: JOBS_DEFAULT_DAYS,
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

/** A date, an amount and years read from the greatest; a name from A. */
export function defaultDescending(sort: JobSort) {
  return sort !== "company" && sort !== "title";
}

function values(params: URLSearchParams, name: string) {
  return [
    ...new Set(
      params
        .getAll(name)
        .map((value) => value.trim())
        .filter(Boolean),
    ),
  ].slice(0, MAX_VALUES);
}

function whole(text: string | null, fallback: number) {
  const number = Number(text);

  return text !== null && Number.isInteger(number) ? number : fallback;
}

/** Read the page's filters from its address. A value that is not one of the choices falls back to the default. */
export function jobQueryFromParams(params: URLSearchParams): JobQuery {
  const sort = JOB_SORTS.find((candidate) => candidate === params.get("sort"));
  const chosen = sort ?? JOBS_INITIAL_QUERY.sort;
  const order = params.get("order");
  const days = whole(params.get("days"), JOBS_DEFAULT_DAYS);

  return {
    days: JOBS_DAY_CHOICES.some((choice) => choice === days)
      ? days
      : JOBS_DEFAULT_DAYS,
    descending:
      order === "asc"
        ? false
        : order === "desc"
          ? true
          : defaultDescending(chosen),
    locations: values(params, "location"),
    page: Math.max(1, whole(params.get("page"), 1)),
    roles: values(params, "role"),
    salaryLevels: values(params, "salary_level"),
    search: params.get("q")?.trim() ?? "",
    sort: chosen,
    sources: values(params, "source"),
    workModels: values(params, "work_model"),
  };
}

/** Write the filters as an address, leaving out whatever is the default so that a plain page has a plain address. */
export function jobQueryToParams(query: JobQuery) {
  const params = new URLSearchParams();

  if (query.search.trim()) params.set("q", query.search.trim());

  for (const [name, list] of [
    ["source", query.sources],
    ["role", query.roles],
    ["location", query.locations],
    ["work_model", query.workModels],
    ["salary_level", query.salaryLevels],
  ] as const) {
    for (const value of list) params.append(name, value);
  }

  if (query.days !== JOBS_DEFAULT_DAYS) params.set("days", String(query.days));

  if (query.sort !== JOBS_INITIAL_QUERY.sort) params.set("sort", query.sort);

  if (query.descending !== defaultDescending(query.sort)) {
    params.set("order", query.descending ? "desc" : "asc");
  }

  if (query.page > 1) params.set("page", String(query.page));

  return params;
}

/** Switch a value on or off in a list, keeping the order the values were picked in. */
export function toggledValue(list: readonly string[], value: string) {
  return list.includes(value)
    ? list.filter((candidate) => candidate !== value)
    : [...list, value];
}

/** Change what is shown. The list starts again from its first page, because the old page may not exist any more. */
export function withFilters(query: JobQuery, change: Partial<JobQuery>) {
  return { ...query, ...change, page: 1 };
}

function offered(picked: string[], values: JobFilterValue[]) {
  const names = new Set(values.map((item) => item.value));
  const kept = picked.filter((value) => names.has(value));

  return kept.length === picked.length ? picked : kept;
}

/**
 * The query without the roles, places, work models and salary bands that the
 * filters no longer offer, because no job of the sources picked has them and
 * they can only match nothing. It is the same query, not a copy, when nothing
 * is left out.
 */
export function offeredOnly(query: JobQuery, filters: JobFilters) {
  const change = {
    locations: offered(query.locations, filters.locations),
    roles: offered(query.roles, filters.roles),
    salaryLevels: offered(query.salaryLevels, filters.salaryLevels),
    workModels: offered(query.workModels, filters.workModels),
  };

  return (Object.keys(change) as (keyof typeof change)[]).every(
    (name) => change[name] === query[name],
  )
    ? query
    : withFilters(query, change);
}

/**
 * Sort by a column, as a click on its heading does: the column that is sorted
 * already runs the other way, and another column starts in its own direction.
 */
export function sortedBy(query: JobQuery, sort: JobSort) {
  return withFilters(query, {
    descending:
      query.sort === sort ? !query.descending : defaultDescending(sort),
    sort,
  });
}

/** Whether anything but the default is picked, so that "Clear filters" has something to clear. */
export function hasFilters(query: JobQuery) {
  return (
    query.search.trim() !== "" ||
    query.sources.length > 0 ||
    query.roles.length > 0 ||
    query.locations.length > 0 ||
    query.workModels.length > 0 ||
    query.salaryLevels.length > 0 ||
    query.days !== JOBS_DEFAULT_DAYS
  );
}
