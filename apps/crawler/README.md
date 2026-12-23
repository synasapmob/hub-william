# Crawler

The hourly job of the Jobs extension: it reads the job sources a server can read and sends them to the API. Design, sources, endpoints and local development are in [docs/architecture/extensions.md](../../docs/architecture/extensions.md).

- `crawl.py` runs the job crawler tool (`contributors/default/tools/job-crawler`) once per source in headless Chrome, and posts each source's run to `POST /internal/jobs/ingest`. Standard library only, Python 3.9 or newer. It gives the tool the eight role groups of the Tools page (`CRAWL_ROLES`), so a career page that lists every department sends only the jobs of those roles; Jobfound, Indeed and Startup.jobs keep their own searches.
- `Dockerfile` builds the image from the repository root: Python 3.12, Google Chrome for Linux x86 (Playwright 1.65.2) and the two files. Build it with `--platform linux/amd64` on an ARM machine.
- `tests/` has the tests, which use a fake tool and a fake API: `python3 -m unittest discover -s apps/crawler/tests`.

Settings are environment variables; the top of `crawl.py` lists them. `API_URL` and `CRAWLER_KEY` are required, and the key is the `crawler` entry of the API's `SHOP_KEYS`.

The sources a server cannot read (ITviec, TopCV, Indeed, Startup.jobs, JobStreet) are not opened: each run sends them to the API as `blocked`, so the database records why they have no jobs, and the Jobs page shows only the sources that have jobs.

Employment Hero, ONE Tech Stop and Vinova are read by default but have only been run from a Mac so far, not from Railway: if the status of any of them there is `blocked` or `empty`, move it from `CRAWL_SOURCES` to `CRAWL_BLOCKED`.
