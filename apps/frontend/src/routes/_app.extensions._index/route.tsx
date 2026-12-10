import {
  ArrowRight,
  Briefcase,
  MousePointerClick,
  Puzzle,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router";

import Center from "@/components/ui/center";
import Flex from "@/components/ui/flex";
import { EXTENSIONS } from "@/services/extensions/extensions-catalog";

const extensionIcons: Record<string, LucideIcon> = {
  "auto-gplx": MousePointerClick,
  jobs: Briefcase,
};

/** Every extension, each opening its own page. */
export default function ExtensionsRoute() {
  return (
    <section
      aria-labelledby="extensions-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <header className="border-b border-slate-200/80 bg-card/95 px-5 py-4 backdrop-blur-md">
        <div className="space-y-1">
          <h2
            id="extensions-title"
            className="text-lg font-semibold tracking-tight"
          >
            Extensions
          </h2>

          <p className="max-w-xl text-sm text-muted-foreground">
            Small apps that grow out of the tools. Each one has a page of its
            own.
          </p>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6 sm:px-6 sm:py-8">
        <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
          {EXTENSIONS.map((extension) => {
            const ExtensionIcon = extensionIcons[extension.id] ?? Puzzle;

            return (
              <li key={extension.id}>
                <Link
                  to={extension.href}
                  className="group flex size-full flex-col rounded-2xl border border-slate-200/90 bg-card p-4 text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
                >
                  <Flex className="items-center justify-between gap-3">
                    <Center className="size-10 rounded-xl bg-slate-100 text-slate-700">
                      <ExtensionIcon aria-hidden="true" className="size-5" />
                    </Center>

                    <ArrowRight
                      aria-hidden="true"
                      className="size-4 text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:text-indigo-500"
                    />
                  </Flex>

                  <h3 className="mt-4 text-base font-semibold">
                    {extension.title}
                  </h3>

                  <p className="mt-1 text-sm text-muted-foreground">
                    {extension.summary}
                  </p>
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
