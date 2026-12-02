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
import { sourceTags, type JobSourceTag } from "@/services/jobs/jobs-sources";
import type {
  JobFilters,
  JobFilterValue,
  JobQuery,
} from "@/services/jobs/jobs-types";
import { agoLabel } from "@/utils/utils.jobs-format";
import {
  JOBS_DAY_CHOICES,
  JOBS_DEFAULT_DAYS,
  toggledValue,
  withFilters,
} from "@/utils/utils.jobs-query";

const trigger = tv({
  base: "gap-1.5 font-mono text-xs",
  variants: {
    active: {
      true: "border-zinc-900 bg-zinc-900 text-white hover:bg-zinc-800 hover:text-white",
    },
  },
});

const mark = tv({
  base: "text-[10px] opacity-70",
  variants: { quiet: { true: "italic" } },
});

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

          <span className={mark()}>{item.count}</span>
        </TagButton>
      ))}
    </FilterPopover>
  );
}

/** What a source's tag says beside its name: how many jobs it has, or why it has none. */
function sourceMark(tag: JobSourceTag) {
  if (tag.state === "live") return tag.jobs;

  return tag.state === "waiting" ? "not read yet" : tag.state;
}

interface FilterButtonsProps {
  filters: JobFilters;
  query: JobQuery;
  onChange: (query: JobQuery) => void;
}

function FilterButtons({ filters, query, onChange }: FilterButtonsProps) {
  return (
    <>
      <FilterPopover label="Source" picked={query.sources.length}>
        {sourceTags(filters.sources, agoLabel).map((tag) => {
          const picked = query.sources.includes(tag.value);

          return (
            <TagButton
              key={tag.value}
              selected={picked}
              disabled={tag.jobs === 0 && !picked}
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

              <span className={mark({ quiet: tag.state !== "live" })}>
                {sourceMark(tag)}
              </span>
            </TagButton>
          );
        })}
      </FilterPopover>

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
  if (filters.isPending) {
    return [0, 1, 2].map((key) => (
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
