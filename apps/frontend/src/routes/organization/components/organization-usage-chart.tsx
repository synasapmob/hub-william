import { useState } from "react";
import { tv } from "tailwind-variants";

import type { OrganizationUsageDay } from "@/services/organizations/organizations-types";
import { organizationAxisTop } from "@/utils/utils.organization-usage";

import {
  formatCount,
  formatRequests,
  formatUsageDay,
} from "../utils/organization-format";

const dailyBar = tv({
  base: "w-full max-w-5 rounded-t transition-colors",
  variants: {
    active: { true: "bg-indigo-700", false: "bg-indigo-500" },
  },
});

interface OrganizationUsageChartProps {
  days: OrganizationUsageDay[];
  metric?: "requests" | "tokens";
}

export default function OrganizationUsageChart({
  days,
  metric = "requests",
}: OrganizationUsageChartProps) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const bars = days.map((day) => {
    const value = metric === "tokens" ? day.knownTotalTokens : day.requests;

    return {
      date: day.date,
      label:
        metric === "requests"
          ? formatRequests(value)
          : day.requests > 0 && day.tokenKnownRequests === 0
            ? "Tokens not reported"
            : `${formatCount(value)} tokens`,
      value,
    };
  });
  const top = organizationAxisTop(Math.max(0, ...bars.map((bar) => bar.value)));
  const tick = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
    notation: top < 10_000 ? "standard" : "compact",
  });
  const first = days.at(0);
  const last = days.at(-1);
  const active = activeIndex === null ? undefined : bars[activeIndex];
  // Where the active day sits, in percent. Shifting the tooltip back by the
  // same share of its own width keeps it inside the chart at both ends.
  const activePosition =
    activeIndex === null ? 0 : ((activeIndex + 0.5) / bars.length) * 100;

  return (
    <figure className="grid grid-cols-[auto_minmax(0,1fr)] gap-2 text-[10px]/3 text-zinc-500">
      <div
        aria-hidden="true"
        className="-my-1.5 flex flex-col justify-between text-right tabular-nums"
      >
        <span>{tick.format(top)}</span>

        <span>{tick.format(top / 2)}</span>

        <span>0</span>
      </div>

      <div className="relative h-40 border-b border-zinc-300">
        <div className="absolute inset-x-0 top-0 border-t border-zinc-100" />

        <div className="absolute inset-x-0 top-1/2 border-t border-zinc-100" />

        <ol
          aria-label={metric === "tokens" ? "Tokens by day" : "Requests by day"}
          className="relative flex h-full rounded-sm outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
          // Focus shows the latest day, and the arrow keys move from there.
          onBlur={() => setActiveIndex(null)}
          onFocus={() => setActiveIndex((index) => index ?? bars.length - 1)}
          onKeyDown={(event) => {
            const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
            if (!step) return;

            event.preventDefault();
            setActiveIndex((index) =>
              Math.min(
                Math.max((index ?? bars.length) + step, 0),
                bars.length - 1,
              ),
            );
          }}
          onPointerLeave={(event) => {
            // A finger always leaves when it lifts, so a tapped day stays.
            if (event.pointerType === "mouse") setActiveIndex(null);
          }}
          tabIndex={0}
        >
          {bars.map((bar, index) => (
            <li
              key={bar.date}
              className="flex h-full min-w-0 flex-1 items-end justify-center px-px"
              onPointerEnter={() => setActiveIndex(index)}
            >
              <div
                aria-hidden="true"
                className={dailyBar({ active: index === activeIndex })}
                style={{
                  height: `${(bar.value / top) * 100}%`,
                  minHeight: bar.value > 0 ? 2 : 0,
                }}
              />

              <p className="sr-only">
                {formatUsageDay(bar.date)}: {bar.label}
              </p>
            </li>
          ))}
        </ol>

        {active ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute z-10 rounded-md bg-foreground px-2.5 py-1.5 text-[11px]/4 whitespace-nowrap text-zinc-300 shadow-md"
            style={{
              bottom: `calc(${(active.value / top) * 100}% + 0.5rem)`,
              left: `${activePosition}%`,
              transform: `translateX(-${activePosition}%)`,
            }}
          >
            <p className="font-semibold text-background">{active.label}</p>

            <p>{formatUsageDay(active.date)}</p>
          </div>
        ) : null}
      </div>

      {first && last ? (
        <figcaption className="col-start-2 flex justify-between gap-2">
          <time dateTime={first.date}>{formatUsageDay(first.date)}</time>

          <time dateTime={last.date}>{formatUsageDay(last.date)}</time>
        </figcaption>
      ) : null}
    </figure>
  );
}
