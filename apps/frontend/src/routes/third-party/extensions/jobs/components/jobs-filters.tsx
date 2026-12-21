import type { UseQueryResult } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import type { PropsWithChildren } from "react";
import { tv } from "tailwind-variants";

import TagButton from "@/components/tag-button";
import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { sourceTags } from "@/services/jobs/jobs-sources";
import type {
  JobFilters,
  JobFilterValue,
  JobQuery,
} from "@/services/jobs/jobs-types";
import { agoLabel } from "@/routes/third-party/extensions/jobs/utils/utils.jobs-format";
import {
  JOBS_DAY_CHOICES,
  JOBS_DEFAULT_DAYS,
  toggledValue,
  withFilters,
} from "@/routes/third-party/extensions/jobs/utils/utils.jobs-query";

const trigger = tv({
  base: "gap-1.5 font-mono text-xs",
  variants: {
    active: {
      true: "border-zinc-900 bg-zinc-900 text-white hover:bg-zinc-800 hover:text-white",
    },
  },
});

/** The number beside a tag's name: how many jobs have it. */
const count = tv({ base: "text-[10px] opacity-70" });

interface FilterPopoverProps extends PropsWithChildren {
  label: string;
  /** How many values are picked in it; the button turns dark and says so while there are any. */
  picked: number;
}

/** One filter as a button that opens its tags, so a row of filters stays one line tall. */
function FilterPopover({ label, picked, children }: FilterPopoverProps) {
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className={trigger({ active: picked > 0 })}
        >
          {label}

          {picked > 0 && (
            <span className="text-[10px] opacity-80">{picked}</span>
          )}

          <ChevronDown aria-hidden="true" className="size-3 opacity-70" />
        </Button>
      </PopoverTrigger>

      <PopoverContent
        align="start"
        className="max-h-80 w-fit max-w-[min(36rem,calc(100vw-2rem))] overflow-y-auto"
      >
        <Flex className="flex-wrap gap-1.5">{children}</Flex>
      </PopoverContent>
    </Popover>
  );
}

interface ValuePopoverProps {
  label: string;
  values: JobFilterValue[];
  selected: string[];
  onChange: (selected: string[]) => void;
}

/** One tag for each value the jobs have, with how many jobs have it. Nothing is shown when no job has a value. */
function ValuePopover({
  label,
  values,
  selected,
  onChange,
}: ValuePopoverProps) {
  if (values.length === 0) return null;

  return (
    <FilterPopover label={label} picked={selected.length}>
      {values.map((item) => (
        <TagButton
          key={item.value}
          selected={selected.includes(item.value)}
          title={item.value}
          onClick={() => onChange(toggledValue(selected, item.value))}
        >
          <span className="max-w-56 truncate">{item.value}</span>

          <span className={count()}>{item.count}</span>
        </TagButton>
      ))}
    </FilterPopover>
  );
}

interface FilterButtonsProps {
  filters: JobFilters;
  query: JobQuery;
  onChange: (query: JobQuery) => void;
}

/** The sources that have jobs. A source nobody has read, or that its site keeps the crawler out of, is not a choice. */
function SourcePopover({ filters, query, onChange }: FilterButtonsProps) {
  const tags = sourceTags(filters.sources, agoLabel);

  if (tags.length === 0) return null;

  return (
    <FilterPopover label="Source" picked={query.sources.length}>
      {tags.map((tag) => (
        <TagButton
          key={tag.value}
          selected={query.sources.includes(tag.value)}
          title={tag.note}
          onClick={() =>
            onChange(
              withFilters(query, {
                sources: toggledValue(query.sources, tag.value),
              }),
            )
          }
        >
          {tag.label}

          <span className={count()}>{tag.jobs}</span>
        </TagButton>
      ))}
    </FilterPopover>
  );
}

function FilterButtons({ filters, query, onChange }: FilterButtonsProps) {
  return (
    <>
      <SourcePopover filters={filters} query={query} onChange={onChange} />

      <ValuePopover
        label="Role"
        values={filters.roles}
        selected={query.roles}
        onChange={(roles) => onChange(withFilters(query, { roles }))}
      />

      <ValuePopover
        label="Location"
        values={filters.locations}
        selected={query.locations}
        onChange={(locations) => onChange(withFilters(query, { locations }))}
      />

      <ValuePopover
        label="Work model"
        values={filters.workModels}
        selected={query.workModels}
        onChange={(workModels) => onChange(withFilters(query, { workModels }))}
      />

      <ValuePopover
        label="Salary"
        values={filters.salaryLevels}
        selected={query.salaryLevels}
        onChange={(salaryLevels) =>
          onChange(withFilters(query, { salaryLevels }))
        }
      />

      <FilterPopover
        label={`Posted: ${query.days === 0 ? "any time" : `${query.days} days`}`}
        picked={query.days === JOBS_DEFAULT_DAYS ? 0 : 1}
      >
        {JOBS_DAY_CHOICES.map((days) => (
          <TagButton
            key={days}
            selected={query.days === days}
            onClick={() => onChange(withFilters(query, { days }))}
          >
            {days === 0 ? "Any time" : `${days} days`}
          </TagButton>
        ))}
      </FilterPopover>
    </>
  );
}

interface JobsFiltersProps {
  filters: UseQueryResult<JobFilters>;
  query: JobQuery;
  onChange: (query: JobQuery) => void;
}

/**
 * The filters, from what the jobs in the database have, as buttons in one row.
 * They are siblings in whatever row holds them, so the row can add its own
 * buttons after them.
 */
export default function JobsFilters({
  filters,
  query,
  onChange,
}: JobsFiltersProps) {
  // One placeholder for each of the six filters (Source, Role, Location, Work model, Salary and
  // Posted), so that the row does not change its length when they arrive.
  if (filters.isPending) {
    return Array.from({ length: 6 }, (_, key) => (
      <Skeleton key={key} aria-hidden="true" className="h-7 w-20 bg-zinc-200" />
    ));
  }

  if (filters.isError) {
    return (
      <p role="alert" className="text-sm text-muted-foreground">
        The filters could not be loaded.{" "}
        <button
          type="button"
          onClick={() => void filters.refetch()}
          className="font-medium text-foreground underline underline-offset-4"
        >
          Try again
        </button>
      </p>
    );
  }

  return (
    <FilterButtons filters={filters.data} query={query} onChange={onChange} />
  );
}
