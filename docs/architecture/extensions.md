# Extensions and the Jobs extension

Extensions are small apps with a page of their own under `/extensions`, beside the Tools page. The first is **Jobs**: IT jobs collected every hour from job boards and company career pages, listed with filters. This document covers the data flow, the tables and endpoints, the crawler job, the pages, which sources a server can read, and how to run all of it locally.

## Data flow

```text
Railway cron (every hour)
  └─ crawler service (apps/crawler: crawl.py runs the job crawler tool once per source, in headless Chrome)
       └─ POST /internal/jobs/ingest  ──private network──►  api ──► Postgres (job_listings, job_source_runs)
                                                              ▲
browser ──► /extensions/jobs ──► GET /api/jobs, GET /api/jobs/filters
```

- **One crawler, one tool.** The crawler job is a thin wrapper (`apps/crawler/crawl.py`, standard library only). The reading is done by the published job crawler tool (`contributors/synasapmob/tools/job-crawler`, see [tools](./tools.md#job-crawler)), run with `--headless --json` so that it writes `jobs.json` beside `report.json`.
- **Per source.** Each source is read on its own and sent as soon as it is read, so a run that is cut off keeps what it finished. A source that came back `empty`, `crashed`, `error` or `unreadable` is read once more after 20 seconds; one that was `blocked` or asked for a human check (`challenge`) is not, because reading it again at once only adds to what the site sees.
- **What could not be read is data, for whoever runs it.** A run that found nothing is still sent, with its status and no jobs, and the sources a server is known not to read (`CRAWL_BLOCKED`) are sent as `blocked` without being read. `job_source_runs` and `GET /jobs/filters` hold it; the page does not show it (see Pages).

## Which sources a server can read

Tested from a Railway container (real Google Chrome 158 in headless mode, 2 pages per source; each blocked source was tried three times, the last with a window under Xvfb) on 2026-12-01:

| Source                                     | From a server                                                                                     |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| ITviec, TopCV, Indeed, Startup.jobs        | Blocked: Cloudflare asked for a human check or blocked the browser, also with a window under Xvfb |
| CareerViet                                 | Read                                                                                              |
| Jobfound                                   | Read, but its own page crashes on some loads, which the tool now reloads (see below)              |
| Employment Hero                            | Read from a container on a Mac on 2026-12-02; not tried from Railway yet                          |
| WorldQuant, Topicus, Symbotic, Lecle, Luce | Read                                                                                              |
| Axon                                       | The page said there are no open roles (not confirmed that Axon has none)                          |

`crawl.py` reads CareerViet, Jobfound, Employment Hero and the six career pages by default (`CRAWL_SOURCES` changes the list). Employment Hero was added after the Railway test: if it comes back `blocked` or `empty` from Railway, move it from `CRAWL_SOURCES` to `CRAWL_BLOCKED`. The four blocked sources are only read when the tool runs on a person's Mac in their own Chrome (`--my-chrome`), which a server cannot do, so `crawl.py` marks them: it sends each as `blocked`, with no jobs and the message "blocked from servers", every run, and does not open their sites, because reading them again every hour only adds to what they see (`CRAWL_BLOCKED` changes the list, empty marks none, and a source named in `CRAWL_SOURCES` is read whatever it says). When a Mac sends those sources too, drop them from `CRAWL_BLOCKED`, or the server's marker would overwrite the Mac's status every hour. The result is a snapshot of one day; a site can change.

**Jobfound's crash.** In a fresh browser its first page load often shows "Application error: a client-side exception has occurred" (in three runs in a fresh container the first load crashed every time; one reload fixed it twice, and the third run still crashed after two reloads, which is why the limit is now three. In a Playwright browser on a Mac the first load crashed and the later ones did not). The source has `crash_text` set, so `read_state()` reports `crashed` at once instead of waiting 20 seconds for cards, and `open_page()` loads the page again up to `PAGE_RELOADS` (3) times. A page that keeps crashing ends as `crashed`, not as "no jobs", and `crawl.py` then reads the source once more.

## API

All in `apps/api/src/api/jobs/`. The migration is `apps/api/migrations/20261201000040_create_job_listings.sql`.

### Tables

| Table             | Holds                                                                                                                                                                                                                                                                       |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `job_listings`    | One row per job, unique on `(url, title)` (Topicus points every job at one page). Title, company, place (`location`, as the site wrote it) and `places` (its location groups), salary and its band, experience, posted day, `first_seen_at`, `last_seen_at`. No description |
| `job_source_runs` | One row per source: the status of its latest run, a message, pages, jobs, `ran_at` and `last_ok_at`                                                                                                                                                                         |

A job is **listed** while `last_seen_at` is within 48 hours (`LISTED_FOR_HOURS`). Nothing is deleted: a job a site took down fades from the list two days after the last run read it, and a source that is blocked for a while keeps showing what it had.

### Endpoints

| Route                        | Who                        | What                                                                                                                                                                                          |
| ---------------------------- | -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /internal/jobs/ingest` | The key named `crawler`    | Stores one or more runs: `{"runs": [{"source", "status", "message", "pages", "jobs": [...]}]}`. Not in the OpenAPI document; the edge blocks `/api/internal`. Up to 20 runs, 10000 jobs, 8 MB |
| `GET /jobs`                  | Anyone, 60 a minute per IP | One page of jobs: `q`, `source`, `role`, `location`, `work_model`, `salary_level` (each `a\|b`), `days` (30; 0 for every date), `sort`, `order`, `page`, `page_size` (50, at most 100)        |
| `GET /jobs/filters`          | Anyone, the same limit     | Each filter's values with counts, and how the latest run of every source went                                                                                                                 |

- **Ingest.** `crawler` holds the `JobsWrite` permission and nothing else ([partner](./partner.md)); a missing, unknown or other key gets the same `403`. A request that is wrong as a whole (no runs, a source named twice, a bad source or status word, too many jobs) is refused with `422` and stores nothing. A job with no title or no `https` address, or the same job twice in a run, is skipped and counted in `skipped`. A posting date before 2000 or after tomorrow is dropped and the job kept. A job that is sent again is updated and its `last_seen_at` set to now; a later run that shows no date keeps the date it had.
- **List.** A job must match every filter that is given and any one of the values inside a filter. `sort` is `posted` (default), `salary`, `experience`, `company` or `title`; a job with nothing to sort by goes last whichever way it runs. A list is written with `|`, which no filter value holds. `days` keeps a job that shows no date. A filter value longer than 100 characters is refused with `422`, never cut: a cut value matches nothing and says nothing.
- **Location groups.** A site writes the place of a job as one text, `Austin or Chicago or New York, United States`, and a filter should offer one entry for it, so the crawler works out the **groups** of a place (`location_groups()` in the job crawler tool) and the API stores them as `places` (a GIN index) and the `location` filter matches any of them (`places && $1`); `GET /jobs/filters` counts each group once per job. The groups are `United States` (every US city and state), `HN`, `HCM`, `Da Nang`, `Asia-Pacific`, `Europe`, `Latin America`, `Middle East` and `Other` (the other Vietnamese provinces, Canada, Armenia, Africa and any place the tool cannot place); a job open in two groups is in both. A place the tool cannot place goes to the `home_group` of its site (Jobfound lists US jobs only, so `United States`; Employment Hero lists Australian jobs only, so `Asia-Pacific`; anywhere else `Other`), and a place it does know is never sent there. The tool is the single place that knows the sites, so the API only keeps what it is sent (at most 12 groups of 80 characters, each once), the sheet and the CSV of a curl run show the same groups, and the place as the page wrote it still shows in the list as `location`. This replaced two earlier versions: the whole sentence as one filter value (at 106 characters the filter cut it to 100, it matched nothing, and the page showed a count and then an empty list), and splitting it into cities in the API (40 entries, one per city). On the 321 jobs of the first local run the list went from 40 places to 8 groups.

## Pages

- **`/extensions`** (`routes/_app.extensions._index`) lists the extensions from `EXTENSIONS` in `services/extensions/extensions-catalog.ts`. A new extension is a line there and a route of its own under `/extensions`. "Extensions" is in `navigationItems`.
- **`/extensions/jobs`** (`routes/_app.extensions.jobs`), top to bottom: a breadcrumb (`‹ Extensions ‹ Jobs`) and a sentence about the page; one **sticky row of filter buttons** (Source, Role, Location, Work model, Salary, Posted), each opening a popover with its tags, and a "Clear filters" button when anything is picked; the search box (title or company, after a 300 ms pause); a line with the number of jobs and when a run last wrote; and the sortable table with its pages. What is picked lives in the address (`utils.jobs-query.ts`), so a filtered list can be shared and the back button undoes a filter. A plain page has a plain address.
- **Filter buttons.** A button turns dark and shows how many values are picked in it. The Posted button names the days it is set to (`Posted: 30 days`). A filter with no value among the listed jobs has no button.
- **Source tags** (inside the Source popover) are the sources that have jobs listed, each with its name and its job count; the tooltip says when it was last read. A source with no job is not shown, whether nobody has read it yet or its site blocks the crawler, and no word such as "blocked" or "problem" is on the page: it is for people looking for a job. Without any source with jobs there is no Source button. What a run could not read stays in `job_source_runs` and in the `sources` of `GET /jobs/filters`, which is where to look (the page's `sourceTags()` in `services/jobs/jobs-sources.ts` is the one place that decides what a visitor sees).
- **Breadcrumb and popovers.** The breadcrumb is the `ui/breadcrumb.tsx` component (shadcn's, on Radix `Slot`), with a chevron before each crumb as in the layout asked for. A popover is as wide as its tags (`w-fit`, at most 36rem or the screen less 2rem) and a tag longer than 14rem is cut with its whole text in the tooltip.
- **Table.** Job (a title opens the job on its own site in a new tab, `rel="noopener noreferrer"`), salary and posted, with salary and posted sortable by their headings; below `2xl` the place and the source sit under the title and experience is left out.
- **Why the page is in the shell's contained mode.** A sticky row only stays put inside the box that scrolls, and on most pages the shell lets the whole document scroll (the shell's `main` has `overflow-y-auto` but no fixed height). `workspace-shell/index.tsx` therefore gives `/extensions/jobs`, like `/agents`, a shell that fills the viewport, so the list scrolls inside the main area while the sidebar and the filter row stay.

## Local development

Everything runs on one machine with Docker for Postgres and the crawler image:

1. **Postgres.** `docker run -d --name hub-william-local-pg -e POSTGRES_USER=hub -e POSTGRES_PASSWORD=<local only> -e POSTGRES_DB=hub_william -p 127.0.0.1:5433:5432 postgres:17-alpine`.
2. **API.** The variables in `apps/api/.env.example` (`DATABASE_URL`, `PROVIDER_CREDENTIAL_ENCRYPTION_KEY`, `GEMINI_OAUTH_CLIENT_SECRET`) plus `SHOP_KEYS=crawler:<at least 32 characters>`; then `pnpm api:dev`. It runs the migrations at start. If a migration file is edited after it ran, drop and create the database again.
3. **Page.** `pnpm dev`, then `/extensions/jobs`; the dev server reaches the API at `http://localhost:8080`.
4. **Crawler.** `docker build --platform linux/amd64 -f apps/crawler/Dockerfile -t hub-william-crawler:local .` and `docker run --rm --platform linux/amd64 -e API_URL=http://host.docker.internal:8080 -e CRAWLER_KEY=<the crawler key> -e CRAWL_SOURCES=careerviet,jobfound -e CRAWL_MAX_PAGES=2 hub-william-crawler:local`. Chrome for Linux has no ARM build (the ARM build failed with "not supported on Linux Arm64"), so an Apple Silicon Mac builds the x86 image, which Docker emulates.
5. **Tests.** `cargo test --manifest-path apps/api/Cargo.toml` (unit tests), the same with `--features database-tests` and `DATABASE_URL` set for the tests that need Postgres (each test gets a database of its own), `python3 -m unittest discover -s apps/crawler/tests`, and the frontend suite.

## Deploying

The crawler is a Railway service of its own with a cron schedule, `0 * * * *` (the schedule is in UTC, runs must be 5 minutes apart or more, the process must exit when done, and a run that is still going when the next is due makes Railway skip the next, per Railway's cron documentation). Its variables are `API_URL` (the API's private address, `API_INTERNAL_URL` of the web apps) and `CRAWLER_KEY`, which must equal the `crawler` entry added to the API's `SHOP_KEYS`. The service is created by hand and deployed with `railway up` like the others; it is not in the deploy workflow.

Verified locally (2026-12-01): the migration, the jobs API tests (15 unit tests and 15 against Postgres), the `crawl.py` tests, and a run of the real image against the local API (CareerViet 100 jobs, Jobfound 145, WorldQuant 77, all stored and listed). Verified locally (2026-12-02): Employment Hero alone in the same image, `CRAWL_MAX_PAGES=10`: 155 jobs read in 69 seconds, all stored (the IT category, 10 pages of 14, and the software developer category, 2 pages), with their Australian places in `Asia-Pacific`. Its IT category also lists some jobs that are not IT (an account executive, a payroll officer), which the page shows like the rest. Not verified: a run of the image on Railway, a full run of every source (the local run read 2 pages each), how long a full run takes in headless mode (pages are read one at a time there, so slower than the side-by-side reading of the Mac mode), what it costs on Railway, and the terms of use of the sources (not read). Showing a job means linking to the site that posted it: only a title, company, place, salary and dates are stored, no description.

## Not built

- The four blocked sources have no way in yet: a Mac running the tool every hour and sending to `POST /internal/jobs/ingest` with the same key would do it (and `CRAWL_BLOCKED` would then drop them).
- Closing a job when its source is read in full and it is not there; the 48 hour fade stands in for it.
