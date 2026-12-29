import Flex from "@/components/ui/flex";
import { Skeleton } from "@/components/ui/skeleton";

// Fixed heights, in percent, so the placeholder never jitters between renders.
const barHeights = [35, 60, 25, 75, 50, 20, 65, 45, 85, 30, 55, 40, 70, 25];

// Mirrors OrganizationUsageChart: the axis, the bars and the date row, at the
// same heights.
export default function OrganizationUsageChartSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-2"
    >
      <Flex className="-my-1 flex-col items-end justify-between">
        <Skeleton className="h-2 w-5 bg-zinc-200" />

        <Skeleton className="h-2 w-4 bg-zinc-200" />

        <Skeleton className="size-2 bg-zinc-200" />
      </Flex>

      <Flex className="h-40 border-b border-zinc-300">
        {barHeights.map((height, index) => (
          <Flex
            key={index}
            className="h-full min-w-0 flex-1 items-end justify-center px-px"
          >
            <Skeleton
              className="w-full max-w-5 rounded-t rounded-b-none bg-zinc-200"
              style={{ height: `${height}%` }}
            />
          </Flex>
        ))}
      </Flex>

      <Flex className="col-start-2 h-3 items-center justify-between">
        <Skeleton className="h-2 w-10 bg-zinc-200" />

        <Skeleton className="h-2 w-10 bg-zinc-200" />
      </Flex>
    </div>
  );
}
