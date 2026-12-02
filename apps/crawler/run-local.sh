#!/usr/bin/env bash
# Stands in for the Railway cron on your own computer.
#
# Railway starts the crawler image every 5 minutes. Nothing does that locally, so a press of the
# Jobs page's Scan button waits for a crawler that never comes, and its request is dropped after
# 30 minutes without anything having been scanned. This runs the image over and over, a few seconds
# apart: each run asks the API whether a scan is due (the hour, or a press of Scan) and exits at
# once when none is, so it costs a container start, not a browser.
#
# usage: CRAWLER_KEY=<the crawler key> apps/crawler/run-local.sh      (Ctrl-C to stop)
#
#   CRAWLER_KEY      required: the key after `crawler:` in the API's SHOP_KEYS
#   API_URL          default http://host.docker.internal:8080, the API on your computer seen from the container
#   CRAWL_SOURCES    default employmenthero: one site, so that the scan of the hour does not open every site
#                    every hour while this runs; give more as a,b,c to read more
#   CRAWL_MAX_PAGES  default 2 (pages per source; 0 reads them all)
#   INTERVAL         default 20, seconds between two looks
#   IMAGE            default hub-william-crawler:local. Build it first, from the repository root:
#                    docker build --platform linux/amd64 -f apps/crawler/Dockerfile -t hub-william-crawler:local .

set -euo pipefail

: "${CRAWLER_KEY:?Set CRAWLER_KEY to the key after crawler: in SHOP_KEYS of the API.}"
image="${IMAGE:-hub-william-crawler:local}"
interval="${INTERVAL:-20}"

if ! docker image inspect "$image" >/dev/null 2>&1; then
  echo "No image $image. Build it from the repository root:" >&2
  echo "  docker build --platform linux/amd64 -f apps/crawler/Dockerfile -t $image ." >&2
  exit 1
fi

echo "Looking for a scan every ${interval} s. Ctrl-C to stop."
while true; do
  docker run --rm --platform linux/amd64 \
    -e API_URL="${API_URL:-http://host.docker.internal:8080}" \
    -e CRAWLER_KEY \
    -e CRAWL_SOURCES="${CRAWL_SOURCES:-employmenthero}" \
    -e CRAWL_MAX_PAGES="${CRAWL_MAX_PAGES:-2}" \
    "$image" || echo "the crawler exited with status $?" >&2
  sleep "$interval"
done
