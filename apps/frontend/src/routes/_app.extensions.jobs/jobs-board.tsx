import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ChevronLeft, Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import { Input } from "@/components/ui/input";
import { jobsService } from "@/services/jobs/jobs-service";
import { agoLabel } from "@/utils/utils.jobs-format";
import {
  JOBS_INITIAL_QUERY,
  hasFilters,
  jobQueryFromParams,
  jobQueryToParams,
  offeredOnly,
  sortedBy,
  withFilters,
} from "@/utils/utils.jobs-query";

import JobsActions from "./jobs-actions";
import JobsFilters from "./jobs-filters";
import JobsResults from "./jobs-results";

/** How long the search box waits for a pause in typing before it asks for the jobs. */
const SEARCH_PAUSE_MS = 300;

/**
 * The jobs the crawler collects. What is picked lives in the address, so a
 * filtered list can be shared and the back button undoes a filter.
 */
export default function JobsBoard() {
  const [params, setParams] = useSearchParams();
  const query = useMemo(() => jobQueryFromParams(params), [params]);
  const [searchText, setSearchText] = useState(query.search);

  // What the filters offer follows the sources picked: a source that has only Ho Chi Minh jobs offers only HCM.
  const filters = useQuery({
    placeholderData: keepPreviousData,
    queryFn: () => jobsService.filters(query.sources),
    queryKey: [...jobsService.queryKey, "filters", query.sources],
    staleTime: 60_000,
  });
  const jobs = useQuery({
    placeholderData: keepPreviousData,
    queryFn: () => jobsService.list(query),
    queryKey: [...jobsService.queryKey, "list", query],
  });

  // A role or a place the sources picked do not have would match nothing, so it leaves the address once the
  // filters of those sources are known (not while the filters of the sources before them are still shown).
  useEffect(() => {
    if (!filters.data || filters.isPlaceholderData) return;

    const offered = offeredOnly(query, filters.data);

    if (offered !== query)
      setParams(jobQueryToParams(offered), { replace: true });
  }, [filters.data, filters.isPlaceholderData, query, setParams]);

  // The search box is the person's own text; the address follows once they pause.
  useEffect(() => {
    if (searchText.trim() === query.search) return;

    const timer = setTimeout(
      () =>
        setParams(
          jobQueryToParams(withFilters(query, { search: searchText })),
          { replace: true },
        ),
      SEARCH_PAUSE_MS,
    );

    return () => clearTimeout(timer);
  }, [query, searchText, setParams]);

  return (
    <section
      aria-labelledby="jobs-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <h2 id="jobs-title" className="sr-only">
        Jobs
      </h2>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <header className="space-y-2 px-5 pt-5 pb-4 sm:px-6">
          <Breadcrumb>
            <BreadcrumbList className="font-mono text-xs">
              <BreadcrumbSeparator>
                <ChevronLeft />
              </BreadcrumbSeparator>

              <BreadcrumbItem>
                <BreadcrumbLink asChild>
                  <Link to="/extensions">Extensions</Link>
                </BreadcrumbLink>
              </BreadcrumbItem>

              <BreadcrumbSeparator>
                <ChevronLeft />
              </BreadcrumbSeparator>

              <BreadcrumbItem>
                <BreadcrumbPage className="font-medium">Jobs</BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>

          <p className="max-w-xl text-sm text-muted-foreground">
            IT jobs collected every hour from job boards and company career
            pages. A title opens the job on its own site.
          </p>
        </header>

        <div className="sticky top-0 z-10 border-y border-slate-200/80 bg-card/95 px-5 py-2.5 backdrop-blur-md sm:px-6">
          <Flex className="justify-between items-start">
            <div className="space-y-4">
              <Flex className="flex-wrap items-center gap-2">
                <JobsFilters
                  filters={filters}
                  query={query}
                  onChange={(next) => setParams(jobQueryToParams(next))}
                />

                {hasFilters(query) && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setSearchText("");
                      setParams(jobQueryToParams(JOBS_INITIAL_QUERY));
                    }}
                  >
                    Clear filters
                  </Button>
                )}
              </Flex>

              <div className="relative max-w-xl">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400"
                />

                <Input
                  type="search"
                  value={searchText}
                  aria-label="Search jobs by title or company"
                  placeholder="Search by title or company..."
                  onChange={(event) => setSearchText(event.target.value)}
                  className="h-10 w-full rounded-xl bg-card pr-8 pl-9 text-sm"
                />

                {searchText && (
                  <button
                    type="button"
                    aria-label="Clear search"
                    onClick={() => setSearchText("")}
                    className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-0.5 text-slate-400 transition-colors hover:text-slate-600 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
                  >
                    <X aria-hidden="true" className="size-3.5" />
                  </button>
                )}
              </div>
            </div>

            <JobsActions />
          </Flex>
        </div>

        <div className="space-y-4 p-5 sm:px-6">
          {jobs.data && (
            <p className="font-mono text-xs text-muted-foreground">
              <strong className="text-zinc-800">{jobs.data.total}</strong> jobs
              {filters.data?.updatedAt &&
                ` · updated ${agoLabel(filters.data.updatedAt)}`}
            </p>
          )}

          <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-card shadow-xs">
            <JobsResults
              jobs={jobs}
              query={query}
              onSort={(sort) =>
                setParams(jobQueryToParams(sortedBy(query, sort)))
              }
              onPage={(page) => setParams(jobQueryToParams({ ...query, page }))}
              onClear={() => {
                setSearchText("");
                setParams(jobQueryToParams(JOBS_INITIAL_QUERY));
              }}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
