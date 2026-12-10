import { ChevronLeft } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import useSiteOrigin from "@/utils/utils.site-origin";

import AutoGplxGuide from "./auto-gplx-guide";
import AutoGplxInstall from "./auto-gplx-install";
import AutoGplxTour from "./auto-gplx-tour";
import type { SimOs, SimTab } from "./auto-gplx-timeline";

const BADGES = [
  "One window, three tabs",
  "Random waits of 1.3, 1.6 or 1.9 s",
  "Settings kept between runs",
];

function SectionHead({
  children,
  id,
  title,
}: {
  children: string;
  id: string;
  title: string;
}) {
  return (
    <div className="mb-5 space-y-1.5">
      <h2 id={id} className="text-2xl font-bold tracking-tight">
        {title}
      </h2>
      <p className="max-w-2xl text-sm text-muted-foreground">{children}</p>
    </div>
  );
}

/**
 * The Auto GPLX app (macOS and Windows): what it does, a tour of each of its
 * tabs that plays on the page, the command that installs it, and how to use
 * it, in words.
 */
export default function ExtensionsAutoGplxRoute() {
  const siteOrigin = useSiteOrigin();
  const [tab, setTab] = useState<SimTab>("click");
  const [os, setOs] = useState<SimOs>("mac");

  return (
    <section
      aria-labelledby="auto-gplx-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <div className="relative isolate min-h-0 flex-1 overflow-y-auto">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-140 bg-[radial-gradient(900px_440px_at_10%_-10%,rgba(59,130,246,0.28),transparent_60%),radial-gradient(800px_440px_at_92%_0%,rgba(139,92,246,0.24),transparent_60%),radial-gradient(700px_380px_at_50%_40%,rgba(56,189,248,0.12),transparent_70%)]"
        />

        <div className="mx-auto w-full max-w-6xl space-y-14 px-5 pt-5 pb-14 sm:px-6">
          <header className="space-y-8">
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
                  <BreadcrumbPage className="font-medium">
                    Auto GPLX
                  </BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>

            <div className="max-w-3xl space-y-5 pt-2">
              <p className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-white/70 px-3 py-1 text-xs font-medium text-blue-700">
                <span
                  aria-hidden="true"
                  className="size-1.5 rounded-full bg-blue-500"
                />
                Auto GPLX · macOS and Windows
              </p>

              <h2
                id="auto-gplx-title"
                className="font-bold tracking-tight text-balance text-4xl/tight sm:text-5xl"
              >
                Click, type and point on a schedule.
              </h2>

              <p className="max-w-2xl text-base text-muted-foreground">
                Auto GPLX moves the mouse to a spot you save on your screen and
                clicks it, on a timer or non-stop, and presses keys or clicks
                positions in the order and at the pace you set. Save a position,
                set your steps, press Start Auto, and press Esc to stop, from
                any app.
              </p>

              <div className="flex flex-wrap gap-3">
                <a
                  href="#install"
                  className="rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-hidden"
                >
                  Install
                </a>

                <a
                  href="#tour"
                  className="rounded-xl border border-slate-300 bg-white/70 px-5 py-2.5 text-sm font-semibold transition-colors hover:bg-white focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-hidden"
                >
                  See how it works
                </a>
              </div>

              <ul className="flex flex-wrap gap-2 pt-1">
                {BADGES.map((badge) => (
                  <li
                    key={badge}
                    className="rounded-full border border-slate-200 bg-white/70 px-3 py-1 text-xs text-muted-foreground"
                  >
                    {badge}
                  </li>
                ))}
              </ul>
            </div>
          </header>

          <section
            aria-labelledby="tour-title"
            className="scroll-mt-4"
            id="tour"
          >
            <SectionHead id="tour-title" title="See how it works">
              A short simulated tour of each tab, playing on a loop. The guide
              below tells you how to set it up.
            </SectionHead>

            <AutoGplxTour
              os={os}
              tab={tab}
              onOsChange={setOs}
              onTabChange={setTab}
            />
          </section>

          <section
            aria-labelledby="install-title"
            className="scroll-mt-4"
            id="install"
          >
            <SectionHead id="install-title" title="Install">
              One command for each system. Everything the app reads or keeps
              stays on your computer.
            </SectionHead>

            <AutoGplxInstall siteOrigin={siteOrigin} />
          </section>

          <section
            aria-labelledby="guide-title"
            className="scroll-mt-4"
            id="guide"
          >
            <SectionHead id="guide-title" title="How to use it">
              The guide of the tab above. Pick another tab to read its guide.
            </SectionHead>

            <div className="space-y-4">
              <AutoGplxGuide os={os} tab={tab} />

              <div className="rounded-2xl border border-slate-200 bg-white/80 p-5 shadow-xs">
                <h3 className="mb-2 text-base font-semibold">Your settings</h3>

                <p className="text-sm text-muted-foreground">
                  The app keeps them in{" "}
                  <code>
                    ~/Library/Application Support/Auto GPLX/state.json
                  </code>{" "}
                  on a Mac and in <code>%APPDATA%\Auto GPLX\state.json</code> on
                  Windows, and puts them back when it opens. Delete the file to
                  start from scratch.
                </p>
              </div>
            </div>
          </section>

          <p className="text-xs text-muted-foreground">
            The tour shows what the app does (the same order of things and the
            same waits), not a screen recording. A real run is a few
            milliseconds late.
          </p>
        </div>
      </div>
    </section>
  );
}
