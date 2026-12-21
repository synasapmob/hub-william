import type { UseQueryResult } from "@tanstack/react-query";
import { SearchX, TriangleAlert } from "lucide-react";
import { tv } from "tailwind-variants";

import { Button } from "@/components/ui/button";
import Center from "@/components/ui/center";
import Flex from "@/components/ui/flex";
import { Skeleton } from "@/components/ui/skeleton";
import type { JobList, JobQuery, JobSort } from "@/services/jobs/jobs-types";
import { hasFilters } from "@/routes/third-party/extensions/jobs/utils/utils.jobs-query";

import JobsTable from "./jobs-table";

const results = tv({
  base: "transition-opacity",
  variants: { refreshing: { true: "opacity-60" } },
});

interface JobsPaginationProps {
  list: JobList;
  onPage: (page: number) => void;
}

/** Which jobs this page holds, and the way to the pages on either side. */
function JobsPagination({ list, onPage }: JobsPaginationProps) {
  const last = Math.max(1, Math.ceil(list.total / list.pageSize));
  const first = (list.page - 1) * list.pageSize + 1;

  return (
    <Flex className="items-center justify-between gap-3 border-t border-zinc-100 p-3">
      <p className="font-mono text-xs text-muted-foreground">
        Showing {first}–{first + list.items.length - 1} of {list.total}
      </p>

      <Flex className="items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          disabled={list.page <= 1}
          onClick={() => onPage(list.page - 1)}
        >
          Previous
        </Button>

        <Button
          variant="outline"
          size="sm"
          disabled={list.page >= last}
          onClick={() => onPage(list.page + 1)}
        >
          Next
        </Button>
      </Flex>
    </Flex>
  );
}

interface JobsResultsProps {
  jobs: UseQueryResult<JobList>;
  query: JobQuery;
  onSort: (sort: JobSort) => void;
  onPage: (page: number) => void;
  onClear: () => void;
}

/** The jobs that match, or why there are none to show. */
export default function JobsResults({
  jobs,
  query,
  onSort,
  onPage,
  onClear,
}: JobsResultsProps) {
  if (jobs.isPending) {
    return (
      <div aria-hidden="true" className="divide-y divide-zinc-100 px-3">
        {[0, 1, 2, 3, 4, 5].map((key) => (
          <div key={key} className="space-y-2 py-4">
            <Skeleton className="h-3.5 w-2/3 bg-zinc-200" />

            <Skeleton className="h-2.5 w-1/3 bg-zinc-100" />
          </div>
        ))}
      </div>
    );
  }

  if (jobs.isError) {
    return (
      <Center className="flex-col gap-3 px-6 py-16 text-center">
        <TriangleAlert aria-hidden="true" className="size-6 text-destructive" />

        <p role="alert" className="text-sm text-muted-foreground">
          {jobs.error.message}
        </p>

        <Button variant="outline" onClick={() => void jobs.refetch()}>
          Try again
        </Button>
      </Center>
    );
  }

  if (jobs.data.items.length === 0) {
    return (
      <Center className="flex-col gap-3 px-6 py-16 text-center">
        <SearchX aria-hidden="true" className="size-6 text-muted-foreground" />

        <p className="text-sm text-muted-foreground">
          {jobs.data.total > 0
            ? "That page does not exist."
            : hasFilters(query)
              ? "No jobs match these filters."
              : "No jobs have been collected yet. The crawler fills this list every hour."}
        </p>

        {jobs.data.total > 0 ? (
          <Button variant="outline" onClick={() => onPage(1)}>
            Go to the first page
          </Button>
        ) : (
          hasFilters(query) && (
            <Button variant="outline" onClick={onClear}>
              Clear filters
            </Button>
          )
        )}
      </Center>
    );
  }

  return (
    <div className={results({ refreshing: jobs.isPlaceholderData })}>
      <JobsTable jobs={jobs.data.items} query={query} onSort={onSort} />

      <JobsPagination list={jobs.data} onPage={onPage} />
    </div>
  );
}
