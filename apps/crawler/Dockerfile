# The hourly job crawler (see apps/crawler/README.md). Build context is the repository root, as for the other
# images: it copies the published tool and the wrapper that runs it.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1

# Real Google Chrome, which the tool prefers, and the libraries Playwright's own Node needs (libatomic1).
# Playwright is pinned to the version tested on 2026-12-01.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates libatomic1 \
    && pip install --no-cache-dir playwright==1.65.2 \
    && playwright install --with-deps chrome \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home crawler

WORKDIR /app
COPY contributors/synasapmob/tools/job-crawler/job-crawler.py ./job-crawler.py
COPY apps/crawler/crawl.py ./crawl.py

USER crawler
CMD ["python3", "/app/crawl.py"]
