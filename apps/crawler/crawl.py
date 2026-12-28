#!/usr/bin/env python3
"""The hourly job of the Extensions page: read the jobs of the sources a server can read and send them to the API.

For each source it runs the job crawler tool (contributors/default/tools/job-crawler) in its own headless
browser, reads the jobs.json and report.json the tool writes, and posts that source's run to the API at
POST /internal/jobs/ingest. A source is sent as soon as it is read, so a run that is cut off keeps what it finished.
A source that was blocked is sent too, with no jobs and its status, so that what a run could not read is on record.

The sources a server is known not to be able to read (CRAWL_BLOCKED) are not read at all: reading them again every hour
only adds to what their sites see. They are sent as blocked, with no jobs, so that the database says why a source is
missing, and the page leaves them out, because a visitor sees the sources that have jobs and nothing else.

Settings come from the environment:

  API_URL               where the API is, such as http://api.railway.internal:8080 (required)
  CRAWLER_KEY           the key issued to the name `crawler` in the API's SHOP_KEYS (required)
  CRAWL_SOURCES         comma-separated source names (default: the sources a server could read in the test of 2026-12-01,
                        JobCube, Employment Hero, ONE Tech Stop and Vinova, read from Railway since, and Airwallex, which only a local
                        run has read so far)
  CRAWL_BLOCKED         comma-separated names of sources to mark blocked and not read (default: the four a server could
                        not read in that test, and JobStreet, blocked from Railway on 2026-12-16); a source in CRAWL_SOURCES is read, whatever this says; empty marks none
  CRAWL_MAX_PAGES       pages per source, 0 for all of them (default 0)
  CRAWL_ROLES           comma-separated role groups to keep (default: the eight the Tools page offers); a source is read
                        in full and only the jobs of these roles are sent; empty keeps every job
  CRAWL_SOURCE_TIMEOUT  seconds one source may take before it is given up (default 1500)
  CRAWL_RETRY_PAUSE     seconds before a source that came back empty is read once more (default 20)
  CRAWLER_TOOL          the tool's file (default /app/job-crawler.py)

Exit status: 0 when every source was sent to the API (whatever its own status), 1 when the API could not take one,
2 when it is not set up. Standard library only, Python 3.9 or newer.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

# The sources a Railway container could read on 2026-12-01, and Employment Hero, added on 2026-12-02 after a run in the
# same image on a Mac (a home address): it has not been tried from Railway yet, so if its status there is not ok it
# is a candidate for CRAWL_BLOCKED. JobCube was read from Railway on 2026-12-16 (about 1450 jobs in 19 minutes).
# ONE Tech Stop was added on 2026-12-21 after a headless run on a Mac (12 jobs, no human check); like Employment Hero,
# it is a candidate for CRAWL_BLOCKED if its status from Railway is not ok. So is Vinova, added on 2026-12-23 after a
# headless run on a Mac (29 jobs, no human check) and one in this job's image there (5 jobs of the roles below).
# Employment Hero, ONE Tech Stop and Vinova have all come back ok from Railway since (its logs, seen on 2026-12-28).
# Airwallex was added on 2026-12-28 after a headless run on a Mac (522 jobs, 86 of the roles below, no human check): it is
# a candidate for CRAWL_BLOCKED if its status from Railway is not ok.
DEFAULT_SOURCES = "careerviet,jobfound,employmenthero,worldquant,topicus,symbotic,lecle,luce,axon,jobcube,onetechstop,vinova,airwallex"
# Tested from a Railway container on 2026-12-01: their sites asked the browser for a human check or blocked it, in
# headless Chrome and with a window under Xvfb. JobStreet answered the same way on 2026-12-16 (Cloudflare or a rate
# limit). They are read by the tool on a person's Mac, not by this job.
DEFAULT_BLOCKED = "itviec,topcv,indeed,startupjobs,jobstreet"
# The role groups of the job crawler tool (ROLE_GROUPS) and of the Tools page: the jobs the page is for. A career page
# lists every department, sales and legal included, so the tool is given these and keeps only the jobs of them.
DEFAULT_ROLES = "Software Engineer,Fullstack,Frontend,Backend,Mobile,Product Owner,Product Manager,Solution Engineer"
# The tool turns each --role into a search of its own on these sites (Jobfound would run eight searches in place of its
# two, and a full headless run of it has not been timed), so they are not given the roles and keep their own searches.
ROLE_SEARCHED = {"jobfound", "indeed", "startupjobs"}
BLOCKED_MESSAGE = "blocked from servers: the site checks the browser, so it is read on a Mac and not here"
# A source that came back with these may be a hiccup of the page (Jobfound's own script sometimes crashes on
# load), so it is read once more. A source that was blocked or asked for a human check is left alone: reading
# it again at once only adds to what the site sees.
RETRY_STATUSES = {"empty", "error", "unreadable", "crashed"}
SEND_ATTEMPTS = 3


def log(message):
    print("[crawl] %s" % message, flush=True)


def newest(folder, name):
    """The newest file called `name` in the dated run folders the tool makes inside `folder`."""
    found = sorted(Path(folder).glob("*/" + name))
    return found[-1] if found else None


def read_once(tool, source, folder, max_pages, timeout, roles=()):
    """Run the tool for one source; return its run as the API takes it."""
    command = [sys.executable, str(tool), "--sources=" + source, "--headless", "--json",
               "--output-dir=" + str(folder), "--max-pages=%d" % max_pages]
    if roles and source not in ROLE_SEARCHED:
        command.append("--role=" + ",".join(roles))
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"source": source, "status": "error", "message": "gave up after %d seconds" % timeout, "pages": 0, "jobs": []}

    report_file, jobs_file = newest(folder, "report.json"), newest(folder, "jobs.json")
    if report_file is None or jobs_file is None:
        tail = " ".join((done.stderr or done.stdout or "").split())[-300:]
        return {"source": source, "status": "error", "message": "the tool wrote no report: " + tail, "pages": 0, "jobs": []}

    entry = json.loads(report_file.read_text(encoding="utf-8")).get("sources", {}).get(source, {})
    return {
        "source": source,
        "status": entry.get("status", "error"),
        "message": entry.get("message", ""),
        "pages": entry.get("pages", 0),
        "jobs": json.loads(jobs_file.read_text(encoding="utf-8")),
    }


def read_source(tool, source, work, max_pages, timeout, retry_pause, sleep=time.sleep, roles=()):
    run = read_once(tool, source, Path(work) / (source + "-1"), max_pages, timeout, roles)
    if run["status"] in RETRY_STATUSES:
        log("%s: %s (%s); reading it once more in %d s" % (source, run["status"], run["message"] or "no message", retry_pause))
        sleep(retry_pause)
        again = read_once(tool, source, Path(work) / (source + "-2"), max_pages, timeout, roles)
        if again["status"] == "ok" or again["jobs"]:
            run = again
    return run


def blocked_run(source):
    """What is sent for a source that is not read here: it is blocked, and no job came of it."""
    return {"source": source, "status": "blocked", "message": BLOCKED_MESSAGE, "pages": 0, "jobs": []}


def names(text):
    return [name.strip() for name in text.split(",") if name.strip()]


def send(api_url, key, run, sleep=time.sleep):
    """Post one source's run. A refusal from the API (a 4xx) is final; a network error or a 5xx is tried again."""
    body = json.dumps({"runs": [run]}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        api_url.rstrip("/") + "/internal/jobs/ingest", data=body, method="POST",
        headers={"authorization": "Bearer " + key, "content-type": "application/json"})
    for attempt in range(1, SEND_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == SEND_ATTEMPTS:
                raise SendError("the API answered %d: %s" % (error.code, error.read().decode("utf-8", "replace")[:200]))
        except (urllib.error.URLError, OSError, ValueError) as error:
            if attempt == SEND_ATTEMPTS:
                raise SendError("could not reach the API: %s" % error)
        sleep(5 * attempt)
    raise SendError("unreachable")


class SendError(Exception):
    pass


def main(environ=None, sleep=time.sleep):
    environ = os.environ if environ is None else environ
    api_url, key = environ.get("API_URL", ""), environ.get("CRAWLER_KEY", "")
    if not api_url or not key:
        print("Set API_URL and CRAWLER_KEY (see the top of this file).", file=sys.stderr)
        return 2
    sources = names(environ.get("CRAWL_SOURCES", DEFAULT_SOURCES))
    blocked = [name for name in names(environ.get("CRAWL_BLOCKED", DEFAULT_BLOCKED)) if name not in sources]
    tool = Path(environ.get("CRAWLER_TOOL", "/app/job-crawler.py"))
    max_pages = int(environ.get("CRAWL_MAX_PAGES", "0"))
    roles = names(environ.get("CRAWL_ROLES", DEFAULT_ROLES))
    timeout = int(environ.get("CRAWL_SOURCE_TIMEOUT", "1500"))
    retry_pause = int(environ.get("CRAWL_RETRY_PAUSE", "20"))

    failed = False
    with tempfile.TemporaryDirectory(prefix="crawl-") as work:
        for source in sources:
            started = time.monotonic()
            run = read_source(tool, source, work, max_pages, timeout, retry_pause, sleep, roles)
            try:
                summary = send(api_url, key, run, sleep)
            except SendError as error:
                log("%s: %s, %d jobs read, NOT sent: %s" % (source, run["status"], len(run["jobs"]), error))
                failed = True
                continue
            log("%s: %s, %d jobs read in %d s, API wrote %d and skipped %d" % (
                source, run["status"], len(run["jobs"]), time.monotonic() - started, summary.get("written", 0), summary.get("skipped", 0)))

        for source in blocked:
            try:
                send(api_url, key, blocked_run(source), sleep)
            except SendError as error:
                log("%s: marked blocked, NOT sent: %s" % (source, error))
                failed = True
                continue
            log("%s: marked blocked, not read" % source)

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
