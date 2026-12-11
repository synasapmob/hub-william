# Jobs

IT jobs collected every hour from job boards and company career pages, with filters for source, role, location and salary.

The page is `/extensions/jobs`. The jobs come from the [job crawler](../../tools/job-crawler/job-crawler.md) tool, which an hourly service (`apps/crawler`) runs once per source and sends to the API (`apps/api`). Nothing of it is in this folder but this page of documentation: the extension is the crawler, the API and the page together.
