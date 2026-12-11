import { useState } from "react";

import CatalogueToolbar from "@/components/catalogue-toolbar";
import { extensionsService } from "@/services/extensions/extensions-service";

import ExtensionsCatalogCard from "./extensions-catalog-card";

interface ExtensionsCatalogProps {
  contributor?: string | null;
}

/** The shared extensions, or those of one contributor, laid out as the Tools page is. */
export default function ExtensionsCatalog({
  contributor = null,
}: ExtensionsCatalogProps) {
  const [searchQuery, setSearchQuery] = useState("");

  const extensions = extensionsService.extensions(contributor);
  const visibleExtensions = extensions.filter((extension) =>
    extensionsService.matchesQuery(extension, searchQuery),
  );

  return (
    <section
      aria-labelledby="extensions-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <h2 id="extensions-title" className="sr-only">
        Extensions
      </h2>

      <CatalogueToolbar
        base="/extensions"
        contributor={contributor}
        contributors={extensionsService.contributors().map((name) => ({
          name,
          count: extensionsService.extensions(name).length,
        }))}
        placeholder={
          contributor
            ? `Search @${contributor}'s extensions...`
            : "Search extensions..."
        }
        counts={[{ value: extensions.length, label: "extensions" }]}
        searchQuery={searchQuery}
        onSearchQueryChange={setSearchQuery}
      />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6 sm:px-6 sm:py-8">
        {visibleExtensions.length > 0 ? (
          <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {visibleExtensions.map((extension) => (
              <ExtensionsCatalogCard key={extension.id} extension={extension} />
            ))}
          </ul>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-card/80 px-6 py-16 text-center">
            <p className="text-sm font-medium text-zinc-800">
              {searchQuery
                ? `No extension matches “${searchQuery}”.`
                : "No extensions here yet."}
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              Search checks extension names and what they do.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
