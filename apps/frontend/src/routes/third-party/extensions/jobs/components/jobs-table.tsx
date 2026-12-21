import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import type { PropsWithChildren } from "react";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { sourceLabel } from "@/services/jobs/jobs-sources";
import type { Job, JobQuery, JobSort } from "@/services/jobs/jobs-types";
import { postedLabel } from "@/routes/third-party/extensions/jobs/utils/utils.jobs-format";

interface SortHeadProps extends PropsWithChildren {
  sort: JobSort;
  query: JobQuery;
  onSort: (sort: JobSort) => void;
  className?: string;
}

/** A column heading that sorts by its column. The one that is sorted says which way, to the screen reader too. */
function SortHead({ sort, query, onSort, className, children }: SortHeadProps) {
  const active = query.sort === sort;

  return (
    <TableHead
      className={className}
      aria-sort={
        active ? (query.descending ? "descending" : "ascending") : "none"
      }
    >
      <button
        type="button"
        onClick={() => onSort(sort)}
        className="inline-flex items-center gap-1 rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        {children}

        {active ? (
          query.descending ? (
            <ArrowDown aria-hidden="true" className="size-3.5" />
          ) : (
            <ArrowUp aria-hidden="true" className="size-3.5" />
          )
        ) : (
          <ChevronsUpDown
            aria-hidden="true"
            className="size-3.5 text-muted-foreground"
          />
        )}
      </button>
    </TableHead>
  );
}

interface JobsTableProps {
  jobs: Job[];
  query: JobQuery;
  onSort: (sort: JobSort) => void;
}

/** One page of jobs. A title opens the job on its own site. */
export default function JobsTable({ jobs, query, onSort }: JobsTableProps) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Job</TableHead>

          <TableHead className="hidden 2xl:table-cell">Location</TableHead>

          <SortHead
            sort="salary"
            query={query}
            onSort={onSort}
            className="hidden sm:table-cell"
          >
            Salary
          </SortHead>

          <SortHead
            sort="experience"
            query={query}
            onSort={onSort}
            className="hidden 2xl:table-cell"
          >
            Experience
          </SortHead>

          <SortHead sort="posted" query={query} onSort={onSort}>
            Posted
          </SortHead>

          <TableHead className="hidden 2xl:table-cell">Source</TableHead>
        </TableRow>
      </TableHeader>

      <TableBody>
        {jobs.map((job) => (
          <TableRow key={job.id}>
            <TableCell className="max-w-96 min-w-52 whitespace-normal">
              <a
                href={job.url}
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-foreground underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
              >
                {job.title}
              </a>

              <p className="text-xs text-muted-foreground">
                {[job.company, job.role].filter(Boolean).join(" · ")}

                <span className="2xl:hidden"> · {sourceLabel(job.source)}</span>
              </p>

              <p className="text-xs text-muted-foreground 2xl:hidden">
                {[job.location, job.workModel].filter(Boolean).join(" · ")}
              </p>
            </TableCell>

            <TableCell className="hidden 2xl:table-cell">
              {job.location || "—"}

              {job.workModel && (
                <span className="ml-1.5 rounded-full bg-zinc-100 px-1.5 py-0.5 text-[10px] text-zinc-600">
                  {job.workModel}
                </span>
              )}
            </TableCell>

            <TableCell className="hidden sm:table-cell">
              {job.salary || "—"}
            </TableCell>

            <TableCell className="hidden 2xl:table-cell">
              {job.experience || "—"}
            </TableCell>

            <TableCell>{postedLabel(job.postedOn)}</TableCell>

            <TableCell className="hidden text-muted-foreground 2xl:table-cell">
              {sourceLabel(job.source)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
