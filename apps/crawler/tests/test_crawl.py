"""Tests for crawl.py, the hourly job. A fake tool and a fake API stand in for the real ones: nothing here opens
a browser or leaves the machine. Run with: python3 -m unittest discover -s apps/crawler/tests"""

import contextlib
import io
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import crawl  # noqa: E402

KEY = "crawler-key-crawler-key-crawler-key"

# The tool's side of the bargain: it takes the options crawl.py gives it and writes a dated folder with report.json
# and jobs.json. What it writes for a source comes from a plan, one step per call: a dict (status, jobs, ...), "crash"
# (exit with no report) or "hang". It also records the options it was called with.
FAKE_TOOL = r'''
import json, os, sys, time
from pathlib import Path

arguments = sys.argv[1:]
options = dict(item.split("=", 1) for item in arguments if item.startswith("--") and "=" in item)
source = options["--sources"]
plan_file = Path(os.environ["FAKE_PLAN"])
plan = json.loads(plan_file.read_text())
calls_file = plan_file.with_suffix(".calls")
calls = json.loads(calls_file.read_text()) if calls_file.exists() else []
calls.append({"source": source, "arguments": arguments})
calls_file.write_text(json.dumps(calls))
number = sum(1 for call in calls if call["source"] == source) - 1
step = plan[source][min(number, len(plan[source]) - 1)]
if step == "crash":
    sys.stderr.write("Traceback: something broke")
    sys.exit(3)
if step == "hang":
    time.sleep(60)
folder = Path(options["--output-dir"]) / "2026-12-01-000000"
folder.mkdir(parents=True)
jobs = step.get("jobs", [])
report = {"sources": {source: {"status": step["status"], "pages": step.get("pages", 1),
                               "jobs": len(jobs), "message": step.get("message", "")}}}
(folder / "report.json").write_text(json.dumps(report))
(folder / "jobs.json").write_text(json.dumps(jobs))
sys.exit(0 if step["status"] == "ok" else 1)
'''


def job(title):
    return {"title": title, "url": "https://example.test/" + title.lower().replace(" ", "-"), "company": "Acme"}


CLAIMED = {"scan": {"id": "scan-1", "kind": "hourly"}, "reason": ""}


class FakeApi:
    """An API that answers the crawler's ingest calls with the given statuses in turn (the last one for ever), tells it
    whether a scan is due (`claim`, with `claim_status`), takes its word that a scan is over (`finish_status`), and keeps
    everything it was sent."""

    def __init__(self, statuses=(200,), claim=CLAIMED, claim_status=200, finish_status=204):
        self.statuses = list(statuses)
        self.requests = []
        self.ingests = 0
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                api.requests.append({"path": self.path, "authorization": self.headers.get("authorization"), "body": body})
                if self.path == "/internal/jobs/scans/claim":
                    status, answer = claim_status, claim
                elif self.path.endswith("/finish"):
                    status, answer = finish_status, None
                else:
                    status = api.statuses[min(api.ingests, len(api.statuses) - 1)]
                    api.ingests += 1
                    answer = {"sources": 1, "written": len(body["runs"][0]["jobs"]), "skipped": 0} if status == 200 else {"code": "x"}
                payload = b"" if answer is None else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class CrawlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "tool.py").write_text(FAKE_TOOL, encoding="utf-8")

    def crawl(self, plan, statuses=(200,), api_options=None, **settings):
        """Run main() with a fake tool following `plan`; return (exit code, the API's requests, the tool's calls, sleeps).
        A run scans at once (CRAWL_NOW) unless `settings` say otherwise, so that most tests are about reading and sending."""
        (self.root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        api = FakeApi(statuses, **(api_options or {}))
        self.addCleanup(api.close)
        environ = {"API_URL": api.url, "CRAWLER_KEY": KEY, "CRAWLER_TOOL": str(self.root / "tool.py"),
                   "CRAWL_SOURCES": ",".join(plan), "CRAWL_BLOCKED": "", "CRAWL_RETRY_PAUSE": "20", "CRAWL_NOW": "1",
                   **settings}
        sleeps = []
        with mock.patch.dict("os.environ", {"FAKE_PLAN": str(self.root / "plan.json")}), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = crawl.main(environ, sleep=sleeps.append)
        calls_file = self.root / "plan.calls"
        calls = json.loads(calls_file.read_text()) if calls_file.exists() else []
        return code, api.requests, calls, sleeps

    def test_each_source_is_read_by_the_tool_and_sent_with_the_crawlers_key(self):
        code, requests, calls, _ = self.crawl({
            "careerviet": [{"status": "ok", "pages": 2, "jobs": [job("Dev A"), job("Dev B")]}],
            "jobfound": [{"status": "ok", "jobs": [job("Dev C")]}],
        })

        self.assertEqual(code, 0)
        self.assertEqual([call["source"] for call in calls], ["careerviet", "jobfound"])
        for argument in ("--sources=careerviet", "--headless", "--json", "--max-pages=0"):
            self.assertIn(argument, calls[0]["arguments"])
        self.assertEqual([request["path"] for request in requests], ["/internal/jobs/ingest"] * 2)
        self.assertEqual({request["authorization"] for request in requests}, {"Bearer " + KEY})
        first = requests[0]["body"]["runs"][0]
        self.assertEqual((first["source"], first["status"], first["pages"]), ("careerviet", "ok", 2))
        self.assertEqual([item["title"] for item in first["jobs"]], ["Dev A", "Dev B"])
        self.assertEqual(len(requests[1]["body"]["runs"]), 1, "one source in each request")

    def test_a_page_limit_is_passed_to_the_tool(self):
        _, _, calls, _ = self.crawl({"careerviet": [{"status": "ok"}]}, CRAWL_MAX_PAGES="2")

        self.assertIn("--max-pages=2", calls[0]["arguments"])

    def test_a_blocked_source_is_sent_with_its_status_and_is_not_read_again(self):
        code, requests, calls, sleeps = self.crawl(
            {"topcv": [{"status": "blocked", "message": "the site blocked this browser"}]})

        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(sleeps, [])
        run = requests[0]["body"]["runs"][0]
        self.assertEqual((run["status"], run["message"], run["jobs"]), ("blocked", "the site blocked this browser", []))

    def test_a_source_that_came_back_empty_is_read_once_more_after_a_pause(self):
        code, requests, calls, sleeps = self.crawl({
            "jobfound": [{"status": "empty", "message": "no job cards appeared"}, {"status": "ok", "jobs": [job("Dev C")]}]})

        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [20])
        run = requests[0]["body"]["runs"][0]
        self.assertEqual((run["status"], len(run["jobs"])), ("ok", 1))
        self.assertEqual(len(requests), 1, "only the second read is sent")

    def test_a_source_that_is_empty_twice_is_sent_as_empty(self):
        _, requests, calls, _ = self.crawl({"jobfound": [{"status": "empty", "message": "no job cards appeared"}]})

        self.assertEqual(len(calls), 2)
        self.assertEqual(requests[0]["body"]["runs"][0]["status"], "empty")

    def test_a_tool_that_crashes_is_an_error_that_is_still_sent(self):
        code, requests, calls, _ = self.crawl({"jobfound": ["crash"]})

        self.assertEqual(code, 0, "the API has the answer, so the run did its work")
        self.assertEqual(len(calls), 2)
        run = requests[0]["body"]["runs"][0]
        self.assertEqual((run["status"], run["jobs"]), ("error", []))
        self.assertIn("the tool wrote no report", run["message"])
        self.assertIn("something broke", run["message"])

    def test_a_tool_that_hangs_is_given_up_on(self):
        _, requests, _, _ = self.crawl({"jobfound": ["hang"]}, CRAWL_SOURCE_TIMEOUT="1")

        run = requests[0]["body"]["runs"][0]
        self.assertEqual((run["status"], run["message"]), ("error", "gave up after 1 seconds"))

    def test_an_api_that_refuses_the_key_fails_the_run_but_every_source_is_still_read(self):
        code, requests, calls, sleeps = self.crawl(
            {"careerviet": [{"status": "ok", "jobs": [job("A")]}], "jobfound": [{"status": "ok", "jobs": [job("B")]}]},
            statuses=(403,))

        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(requests), 2, "a refusal is final: one try each")
        self.assertEqual(sleeps, [])

    def test_a_busy_api_is_tried_again_and_the_run_succeeds(self):
        code, requests, _, sleeps = self.crawl({"careerviet": [{"status": "ok", "jobs": [job("A")]}]}, statuses=(503, 503, 200))

        self.assertEqual(code, 0)
        self.assertEqual(len(requests), 3)
        self.assertEqual(sleeps, [5, 10])

    def test_an_api_that_stays_busy_fails_the_run(self):
        code, requests, _, _ = self.crawl({"careerviet": [{"status": "ok", "jobs": [job("A")]}]}, statuses=(503,))

        self.assertEqual(code, 1)
        self.assertEqual(len(requests), crawl.SEND_ATTEMPTS)

    def test_a_run_with_no_api_or_key_does_not_start(self):
        for environ in ({}, {"API_URL": "http://api.test"}, {"CRAWLER_KEY": KEY}):
            with self.subTest(environ):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(crawl.main(environ), 2)

    def test_a_run_asks_whether_a_scan_is_due_reads_every_source_and_says_it_is_over(self):
        code, requests, calls, _ = self.crawl(
            {"careerviet": [{"status": "ok", "jobs": [job("Dev A")]}], "jobfound": [{"status": "ok"}]}, CRAWL_NOW="")

        self.assertEqual(code, 0)
        self.assertEqual([call["source"] for call in calls], ["careerviet", "jobfound"])
        self.assertEqual(
            [request["path"] for request in requests],
            ["/internal/jobs/scans/claim", "/internal/jobs/ingest", "/internal/jobs/ingest", "/internal/jobs/scans/scan-1/finish"])
        self.assertEqual({request["authorization"] for request in requests}, {"Bearer " + KEY})
        self.assertEqual(requests[-1]["body"], {"outcome": "ok"})

    def test_a_run_with_no_scan_due_reads_nothing_and_opens_no_browser(self):
        for reason in ("running", "nothing_due"):
            with self.subTest(reason):
                code, requests, calls, _ = self.crawl(
                    {"careerviet": [{"status": "ok"}]}, CRAWL_NOW="",
                    api_options={"claim": {"scan": None, "reason": reason}})

                self.assertEqual(code, 0)
                self.assertEqual(calls, [])
                self.assertEqual([request["path"] for request in requests], ["/internal/jobs/scans/claim"])

    def test_a_scan_that_could_not_be_sent_ends_as_failed_and_the_run_fails(self):
        code, requests, _, _ = self.crawl({"careerviet": [{"status": "ok"}]}, statuses=(400,), CRAWL_NOW="")

        self.assertEqual(code, 1)
        self.assertEqual((requests[-1]["path"], requests[-1]["body"]), ("/internal/jobs/scans/scan-1/finish", {"outcome": "failed"}))

    def test_a_source_that_was_blocked_or_empty_is_still_a_scan_that_worked(self):
        code, requests, _, _ = self.crawl({"careerviet": [{"status": "blocked", "message": "no"}]}, CRAWL_NOW="")

        self.assertEqual(code, 0)
        self.assertEqual(requests[-1]["body"], {"outcome": "ok"})

    def test_an_api_that_cannot_be_asked_fails_the_run_before_anything_is_read(self):
        code, requests, calls, _ = self.crawl(
            {"careerviet": [{"status": "ok"}]}, CRAWL_NOW="", api_options={"claim_status": 500})

        self.assertEqual(code, 1)
        self.assertEqual(calls, [])
        self.assertEqual({request["path"] for request in requests}, {"/internal/jobs/scans/claim"})

    def test_an_api_that_cannot_be_told_the_scan_is_over_does_not_fail_what_was_read(self):
        code, requests, _, _ = self.crawl(
            {"careerviet": [{"status": "ok", "jobs": [job("Dev A")]}]}, CRAWL_NOW="", api_options={"finish_status": 500})

        self.assertEqual(code, 0)
        self.assertEqual(requests[1]["path"], "/internal/jobs/ingest")

    def test_crawl_now_scans_without_asking(self):
        _, requests, calls, _ = self.crawl({"careerviet": [{"status": "ok"}]})

        self.assertEqual(len(calls), 1)
        self.assertEqual([request["path"] for request in requests], ["/internal/jobs/ingest"])

    def test_the_default_sources_are_the_ones_a_server_could_read_and_the_others_are_marked_blocked(self):
        self.assertEqual(
            crawl.DEFAULT_SOURCES.split(","),
            ["careerviet", "jobfound", "employmenthero", "worldquant", "topicus", "symbotic", "lecle", "luce", "axon"])
        self.assertEqual(crawl.DEFAULT_BLOCKED.split(","), ["itviec", "topcv", "indeed", "startupjobs"])
        for blocked in crawl.DEFAULT_BLOCKED.split(","):
            self.assertNotIn(blocked, crawl.DEFAULT_SOURCES)

    def test_a_source_a_server_cannot_read_is_marked_blocked_and_never_read(self):
        code, requests, calls, sleeps = self.crawl(
            {"careerviet": [{"status": "ok", "jobs": [job("A")]}]}, CRAWL_BLOCKED="itviec, topcv")

        self.assertEqual(code, 0)
        self.assertEqual([call["source"] for call in calls], ["careerviet"], "the tool is not run for a blocked source")
        self.assertEqual(sleeps, [])
        self.assertEqual([request["body"]["runs"][0]["source"] for request in requests], ["careerviet", "itviec", "topcv"])
        marked = requests[1]["body"]["runs"][0]
        self.assertEqual((marked["status"], marked["jobs"], marked["pages"]), ("blocked", [], 0))
        self.assertIn("blocked from servers", marked["message"])
        self.assertEqual({request["authorization"] for request in requests}, {"Bearer " + KEY})

    def test_a_source_that_is_asked_for_is_read_even_if_it_is_on_the_blocked_list(self):
        code, requests, calls, _ = self.crawl(
            {"itviec": [{"status": "ok", "jobs": [job("A")]}]}, CRAWL_BLOCKED="itviec,topcv")

        self.assertEqual(code, 0)
        self.assertEqual([call["source"] for call in calls], ["itviec"])
        self.assertEqual(
            [(request["body"]["runs"][0]["source"], request["body"]["runs"][0]["status"]) for request in requests],
            [("itviec", "ok"), ("topcv", "blocked")])

    def test_the_blocked_list_is_the_default_and_an_empty_one_marks_nothing(self):
        (self.root / "plan.json").write_text(json.dumps({"careerviet": [{"status": "ok"}]}), encoding="utf-8")
        api = FakeApi()
        self.addCleanup(api.close)
        environ = {"API_URL": api.url, "CRAWLER_KEY": KEY, "CRAWLER_TOOL": str(self.root / "tool.py"),
                   "CRAWL_SOURCES": "careerviet", "CRAWL_NOW": "1"}
        with mock.patch.dict("os.environ", {"FAKE_PLAN": str(self.root / "plan.json")}), \
                contextlib.redirect_stdout(io.StringIO()):
            crawl.main(environ, sleep=lambda _: None)

        self.assertEqual(
            [request["body"]["runs"][0]["source"] for request in api.requests],
            ["careerviet", "itviec", "topcv", "indeed", "startupjobs"])
        self.assertEqual(self.crawl({"careerviet": [{"status": "ok"}]})[1][0]["body"]["runs"][0]["source"], "careerviet")

    def test_a_marker_the_api_refuses_fails_the_run(self):
        code, requests, _, _ = self.crawl(
            {"careerviet": [{"status": "ok", "jobs": [job("A")]}]}, statuses=(200, 403), CRAWL_BLOCKED="itviec")

        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 2)


if __name__ == "__main__":
    unittest.main()
