# Crawler

The job of the Jobs extension: it is started every 5 minutes, asks the API whether a scan is due (the current hour, or the owner's Scan button), and only then reads the job sources a server can read and sends them to the API. Design, sources, endpoints and local development are in [docs/architecture/extensions.md](../../docs/architecture/extensions.md).

- `crawl.py` runs the job crawler tool (`contributors/synasapmob/tools/job-crawler`) once per source in headless Chrome, and posts each source's run to `POST /internal/jobs/ingest`. Standard library only, Python 3.9 or newer.
- `Dockerfile` builds the image from the repository root: Python 3.12, Google Chrome for Linux x86 (Playwright 1.65.2) and the two files. Build it with `--platform linux/amd64` on an ARM machine.
- `run-local.sh` stands in for Railway's cron on your own computer (nothing there starts the crawler, so a press of the Jobs page's Scan button would wait for ever): `CRAWLER_KEY=<the crawler key> apps/crawler/run-local.sh` runs the image every 20 seconds, and each run scans only when the API says a scan is due. It reads only Employment Hero unless `CRAWL_SOURCES` says more.
- `tests/` has the tests, which use a fake tool and a fake API: `python3 -m unittest discover -s apps/crawler/tests`.

Settings are environment variables; the top of `crawl.py` lists them. `API_URL` and `CRAWLER_KEY` are required, and the key is the `crawler` entry of the API's `SHOP_KEYS`.

The sources a server cannot read (ITviec, TopCV, Indeed, Startup.jobs) are not opened: each run sends them to the API as `blocked`, so the database records why they have no jobs, and the Jobs page shows only the sources that have jobs.

Employment Hero is read by default but has only been run from a Mac so far, not from Railway: if its status there is `blocked` or `empty`, move it from `CRAWL_SOURCES` to `CRAWL_BLOCKED`.
