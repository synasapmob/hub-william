import type { JobImportRow } from "@/services/jobs/jobs-types";

import { JOB_CRAWLER_SITES } from "@/utils/utils.job-crawler-command";

/**
 * The groups the job crawler tool puts a place in (`LOCATION_GROUPS` in
 * job-crawler.py). A `jobs.csv` shows them as its location, joined with ", ".
 */
const LOCATION_GROUPS: readonly string[] = [
  "United States",
  "HN",
  "HCM",
  "Da Nang",
  "Asia-Pacific",
  "Europe",
  "Latin America",
  "Middle East",
  "Other",
];

/** The mark Excel and the tool put at the start of a UTF-8 CSV file, so that Excel reads the accents. */
const BYTE_ORDER_MARK = String.fromCharCode(0xfeff);

export class JobsFileError extends Error {}

export interface JobsFile {
  rows: JobImportRow[];
  /** Rows of the file that could not be used here: no title or address, or a site the page does not know. */
  skipped: number;
}

/** Letters and digits only, lower case: `Startup.jobs` and `startupjobs` are one site. */
function squash(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]/g, "");
}

/** The crawler's name for a site from the name a sheet shows (`Employment Hero`) or the crawler's own. */
function sourceOf(label: string) {
  const wanted = squash(label);

  if (!wanted) return null;

  return (
    JOB_CRAWLER_SITES.find(
      (site) => site.value === wanted || squash(site.label) === wanted,
    )?.value ?? null
  );
}

function text(value: unknown) {
  if (typeof value === "string") return value.trim();

  return typeof value === "number" ? String(value) : "";
}

function number(value: unknown) {
  const parsed =
    typeof value === "number" ? value : text(value) ? Number(text(value)) : NaN;

  return Number.isFinite(parsed) ? parsed : null;
}

/** `YYYY-MM-DD` when the three numbers are a day that exists, as the API refuses a request with any other. */
function day(year: number, month: number, date: number) {
  const found = new Date(Date.UTC(year, month - 1, date));
  const real =
    found.getUTCFullYear() === year &&
    found.getUTCMonth() === month - 1 &&
    found.getUTCDate() === date;

  return real
    ? `${String(year).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(date).padStart(2, "0")}`
    : null;
}

/** The day a job was posted, from `2026-11-29` (a `jobs.json`) or `Created at 29-11-2026` (a `jobs.csv`). */
function postedOn(value: string) {
  const iso = value.match(/^(\d{4})-(\d{2})-(\d{2})/);

  if (iso) return day(Number(iso[1]), Number(iso[2]), Number(iso[3]));

  const shown = value.match(/(\d{2})-(\d{2})-(\d{4})/);

  return shown
    ? day(Number(shown[3]), Number(shown[2]), Number(shown[1]))
    : null;
}

/**
 * The groups of a place the sheet shows: `HN, HCM` is two. A place that is not a group (a sheet
 * of an older tool wrote the page's own text) is `Other`, so that it can still be found.
 */
function placesOf(location: string) {
  const parts = location
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);

  if (parts.length === 0) return [];

  return parts.every((part) => LOCATION_GROUPS.includes(part))
    ? [...new Set(parts)]
    : ["Other"];
}

function rowFrom(record: Record<string, unknown>): JobImportRow | null {
  const source = sourceOf(text(record.source));
  const title = text(record.title);
  const url = text(record.url);

  if (!source || !title || !url) return null;

  const location = text(record.location);

  return {
    company: text(record.company),
    experience: text(record.experience),
    experienceYears: number(record.experience_years),
    location,
    places: Array.isArray(record.places)
      ? record.places.map(text).filter(Boolean)
      : placesOf(location),
    postedOn: postedOn(text(record.posted_on) || text(record.posted)),
    role: text(record.role),
    salary: text(record.salary),
    salaryAmount: number(record.salary_amount),
    salaryLevel: text(record.salary_level),
    source,
    title,
    url,
    workModel: text(record.work_model),
  };
}

/**
 * The cells of a CSV file, as Excel and the tool write it: a byte order mark first, cells in quotes
 * when they hold a comma, a quote (written twice) or a line break, and either kind of line end.
 */
export function parseCsv(content: string): string[][] {
  const input = content.startsWith(BYTE_ORDER_MARK)
    ? content.slice(1)
    : content;
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;

  for (let index = 0; index < input.length; index += 1) {
    const char = input[index];

    if (quoted) {
      if (char !== '"') cell += char;
      else if (input[index + 1] === '"') {
        cell += '"';
        index += 1;
      } else quoted = false;
    } else if (char === '"') quoted = true;
    else if (char === ",") {
      row.push(cell);
      cell = "";
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && input[index + 1] === "\n") index += 1;
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else cell += char;
  }

  if (cell !== "" || row.length > 0) rows.push([...row, cell]);

  return rows.filter((cells) => cells.some((value) => value.trim() !== ""));
}

function jsonRecords(content: string) {
  let data: unknown;

  try {
    data = JSON.parse(content);
  } catch {
    throw new JobsFileError("This file is not valid JSON.");
  }

  const list =
    data && typeof data === "object" && "jobs" in data ? data.jobs : data;

  if (!Array.isArray(list)) {
    throw new JobsFileError(
      "This JSON file is not a list of jobs. Pick the jobs.json the job crawler tool wrote.",
    );
  }

  return list.map((item) =>
    item && typeof item === "object" && !Array.isArray(item)
      ? (item as Record<string, unknown>)
      : null,
  );
}

function csvRecords(content: string) {
  const [header = [], ...rows] = parseCsv(content);
  const names = header.map((name) => name.trim().toLowerCase());

  if (!names.includes("title") || !names.includes("url")) {
    throw new JobsFileError(
      "This file has no title and url columns. Pick the jobs.csv or jobs.json the job crawler tool wrote.",
    );
  }

  return rows.map((cells) =>
    Object.fromEntries(names.map((name, at) => [name, cells[at] ?? ""])),
  );
}

/**
 * The jobs of a `jobs.csv` or `jobs.json` that the job crawler tool wrote, as the import takes them.
 * A `jobs.json` holds everything the page can show (the salary band and number, the groups of the
 * place, the day posted); a `jobs.csv` holds the text of each, and the groups of a place, so a job
 * imported from it has no salary band or number.
 */
export function parseJobsFile(name: string, content: string): JobsFile {
  const records =
    /\.json$/i.test(name) || /^\s*[[{]/.test(content)
      ? jsonRecords(content)
      : csvRecords(content);
  const rows: JobImportRow[] = [];
  let skipped = 0;

  for (const record of records) {
    const row = record && rowFrom(record);

    if (row) rows.push(row);
    else skipped += 1;
  }

  if (rows.length === 0) {
    throw new JobsFileError(
      "No row of this file could be imported. A job needs a title, an address and a site the page knows (the source column).",
    );
  }

  return { rows, skipped };
}
