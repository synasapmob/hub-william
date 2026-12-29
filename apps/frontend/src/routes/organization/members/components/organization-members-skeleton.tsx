import { Skeleton } from "@/components/ui/skeleton";

const skeletonRows = [0, 1, 2];

// Mirrors OrganizationUsageRow: three lines, and one from lg up.
export default function OrganizationMembersSkeleton() {
  return (
    <div className="divide-y divide-zinc-100 rounded-xl border border-zinc-200 bg-white shadow-xs">
      <p role="status" className="sr-only">
        Loading members
      </p>

      {skeletonRows.map((key) => (
        <div
          key={key}
          aria-hidden="true"
          className="grid grid-cols-[minmax(0,1fr)_5rem] grid-rows-[1.75rem_1rem_1rem] items-center gap-x-4 gap-y-2 px-3 py-2.5 sm:px-4 lg:h-12 lg:grid-rows-1 lg:grid-cols-[8rem_3rem_minmax(0,1fr)_2rem_6rem_5rem_1.75rem]"
        >
          <Skeleton className="ml-5 h-3 w-24 bg-zinc-200" />

          <Skeleton className="h-3 w-12 justify-self-end bg-zinc-100 lg:justify-self-start" />

          <Skeleton className="col-span-2 h-2 rounded-full bg-zinc-100 lg:col-span-1" />

          <Skeleton className="hidden h-3 bg-zinc-200 lg:block" />

          <Skeleton className="h-3 w-24 bg-zinc-200 lg:w-auto" />

          <Skeleton className="h-3 bg-zinc-200" />
        </div>
      ))}
    </div>
  );
}
