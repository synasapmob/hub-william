import { ChevronLeft } from "lucide-react";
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

import AutoGplxInstall from "./auto-gplx-install";
import AutoGplxSimulator from "./auto-gplx-simulator";

/**
 * The Auto GPLX app: what it does, a simulated tour of each of its tabs, and
 * the command that installs it on macOS and on Windows.
 */
export default function ExtensionsAutoGplxRoute() {
  const siteOrigin = useSiteOrigin();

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

        <div className="mx-auto w-full max-w-6xl space-y-10 px-5 pt-5 pb-14 sm:px-6">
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

            <div className="max-w-3xl space-y-4 pt-2">
              <h2
                id="auto-gplx-title"
                className="font-bold tracking-tight text-balance text-4xl/tight sm:text-5xl"
              >
                Click and point on a schedule.
              </h2>

              <p className="max-w-2xl text-base text-muted-foreground">
                Auto GPLX moves the mouse to a spot you save on your screen and
                clicks it, on a timer or non-stop, and clicks the answers you
                choose by their number (1-, 2-...), wherever they are on the
                screen, in the order and at the pace you set. Save a position,
                set your steps, press Start Auto, and press Esc to stop, from
                any app.
              </p>
            </div>
          </header>

          <AutoGplxSimulator />

          <section aria-labelledby="install-title" className="space-y-5">
            <h2
              id="install-title"
              className="text-2xl font-bold tracking-tight"
            >
              Install
            </h2>

            <AutoGplxInstall siteOrigin={siteOrigin} />
          </section>
        </div>
      </div>
    </section>
  );
}
