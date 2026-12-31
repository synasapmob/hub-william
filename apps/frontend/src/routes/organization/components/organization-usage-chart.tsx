import { Fragment, useState } from "react";
import { tv } from "tailwind-variants";

import type { OrganizationUsageDay } from "@/services/organizations/organizations-types";
import { organizationAxisTop } from "@/utils/utils.organization-usage";

import {
  formatCount,
  formatRequests,
  formatUsageDate,
  formatUsageTokens,
  isUsageHour,
  providerLabel,
} from "../utils/organization-format";
import OrganizationProviderName from "./organization-provider-name";

// The order providers stack in, from the bottom. It never follows their usage,
// so a provider keeps its place from one day to the next. DeepSeek and Gemini
// are both blue, so they sit at opposite ends.
const providerOrder = [
  "deepseek",
  "chatgpt",
  "claude",
  "grok",
  "gemini",
] as const;

const fill = tv({
  base: "bg-zinc-400",
  variants: {
    provider: {
      chatgpt: "bg-agent-chatgpt",
      claude: "bg-agent-claude",
      gemini: "bg-agent-gemini",
      grok: "bg-agent-grok",
      deepseek: "bg-agent-deepseek",
    },
  },
});

// How tall a bar starts, in percent of the chart, so a quiet day next to a busy
// one is still easy to see. The rest of the height follows its usage.
const BAR_START = 10;

const dailyBar = tv({
  base: "flex flex-col-reverse gap-0.5 overflow-hidden rounded-t transition-[filter]",
  variants: {
    active: { true: "" },
    // A day without usage keeps its place as a blank bar of full height.
    empty: { true: "bg-zinc-100" },
  },
  compoundVariants: [
    { active: true, empty: false, className: "brightness-80" },
    { active: true, empty: true, className: "bg-zinc-200" },
  ],
});

const dayTotal = tv({
  base: "col-span-3 grid grid-cols-subgrid text-right font-semibold text-background",
  variants: { summed: { true: "border-t border-zinc-600 pt-0.5" } },
});

function knownProvider(provider: string) {
  return providerOrder.find((id) => id === provider.toLowerCase());
}

function providerRank(provider: string) {
  const known = knownProvider(provider);

  return known ? providerOrder.indexOf(known) : providerOrder.length;
}

interface OrganizationUsageChartProps {
  // Hours instead, when the report is hourly.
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
    const usage = day.providers
      .map((item) => ({
        ...item,
        tokens: formatUsageTokens({ ...item, tokens: item.knownTotalTokens }),
        value: metric === "tokens" ? item.knownTotalTokens : item.requests,
      }))
      .sort((a, b) => b.value - a.value);

    return {
      date: day.date,
      requests: day.requests,
      segments: usage
        .filter((item) => item.value > 0)
        .sort((a, b) => providerRank(a.provider) - providerRank(b.provider)),
      tokens: formatUsageTokens({ ...day, tokens: day.knownTotalTokens }),
      usage,
      value,
    };
  });
  const providers = Array.from(
    new Set(bars.flatMap((bar) => bar.segments.map((item) => item.provider))),
  ).sort((a, b) => providerRank(a) - providerRank(b));
  const top = organizationAxisTop(Math.max(0, ...bars.map((bar) => bar.value)));
  const tick = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
    notation: top < 10_000 ? "standard" : "compact",
  });
  const first = days.at(0);
  const last = days.at(-1);
  const active = activeIndex === null ? undefined : bars[activeIndex];
  // The edges of the active day, in percent. The tooltip goes on the side of it
  // with more room and stays inside the chart, even one too narrow for both: the
  // tooltip is 14rem wide.
  const activeStart = ((activeIndex ?? 0) / bars.length) * 100;
  const activeEnd = (((activeIndex ?? 0) + 1) / bars.length) * 100;

  return (
    <figure className="grid grid-cols-[auto_minmax(0,1fr)] content-start gap-2 text-[10px]/3 text-zinc-500">
      {providers.length > 0 ? (
        <ul className="col-span-2 mb-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px]/4 text-zinc-600">
          {providers.map((provider) => (
            <li key={provider} className="flex items-center gap-1.5">
              <span
                aria-hidden="true"
                className={fill({
                  className: "size-2 rounded-xs",
                  provider: knownProvider(provider),
                })}
              />

              {providerLabel(provider)}
            </li>
          ))}
        </ul>
      ) : null}

      <div
        aria-hidden="true"
        className="-my-1.5 flex flex-col justify-between text-right tabular-nums"
      >
        <span>{tick.format(top)}</span>

        {/* Bars start at 10%, so half of the top is at 55%: 0.5rem of the
            10rem above the middle. */}
        <span className="-translate-y-2">{tick.format(top / 2)}</span>

        <span>0</span>
      </div>

      <div className="relative h-40 border-b border-zinc-300">
        <div className="absolute inset-x-0 top-0 border-t border-zinc-100" />

        <div className="absolute inset-x-0 top-[45%] border-t border-zinc-100" />

        <ol
          aria-label={`${metric === "tokens" ? "Tokens" : "Requests"} by ${first && isUsageHour(first.date) ? "hour" : "day"}`}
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
              className="flex h-full min-w-0 flex-1 flex-col justify-end px-px"
              onPointerEnter={() => setActiveIndex(index)}
            >
              <div
                aria-hidden="true"
                className={dailyBar({
                  active: index === activeIndex,
                  empty: bar.value === 0,
                })}
                style={{
                  height:
                    bar.value > 0
                      ? `${BAR_START + (bar.value / top) * (100 - BAR_START)}%`
                      : "100%",
                }}
              >
                {bar.segments.map((segment) => (
                  <div
                    key={segment.provider}
                    className={fill({
                      className: "min-h-px basis-0",
                      provider: knownProvider(segment.provider),
                    })}
                    style={{ flexGrow: segment.value }}
                  />
                ))}
              </div>

              <p className="sr-only">
                {formatUsageDate(bar.date)}: {formatRequests(bar.requests)},{" "}
                {bar.tokens} tokens
                {bar.usage.map(
                  (item) =>
                    `; ${providerLabel(item.provider)}: ${formatRequests(item.requests)}, ${item.tokens} tokens`,
                )}
              </p>
            </li>
          ))}
        </ol>

        {active ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-0 z-10 grid w-56 grid-cols-[minmax(0,1fr)_auto_auto] gap-x-3 gap-y-0.5 rounded-md bg-foreground px-2.5 py-1.5 text-[11px]/4 whitespace-nowrap text-zinc-300 tabular-nums shadow-md"
            style={
              activeStart + activeEnd < 100
                ? { left: `min(${activeEnd}% + 0.5rem, 100% - 14rem)` }
                : {
                    right: `min(${100 - activeStart}% + 0.5rem, 100% - 14rem)`,
                  }
            }
          >
            <div className="col-span-3 grid grid-cols-subgrid border-b border-zinc-600 pb-0.5">
              <p className="font-semibold text-background">
                {formatUsageDate(active.date)}
              </p>

              <p className="text-right">Requests</p>

              <p className="text-right">Tokens</p>
            </div>

            {active.usage.map((item) => (
              <Fragment key={item.provider}>
                <OrganizationProviderName provider={item.provider} />

                <p className="text-right">{formatCount(item.requests)}</p>

                <p className="text-right">{item.tokens}</p>
              </Fragment>
            ))}

            {/* The day's total, under the line of a sum. A day without usage has
                nothing to add up, and its zeros go right under the head. */}
            <div className={dayTotal({ summed: active.usage.length > 0 })}>
              <p className="col-start-2">{formatCount(active.requests)}</p>

              <p>{active.tokens}</p>
            </div>
          </div>
        ) : null}
      </div>

      {first && last ? (
        <figcaption className="col-start-2 flex justify-between gap-2">
          <time dateTime={first.date}>{formatUsageDate(first.date)}</time>

          <time dateTime={last.date}>{formatUsageDate(last.date)}</time>
        </figcaption>
      ) : null}
    </figure>
  );
}
