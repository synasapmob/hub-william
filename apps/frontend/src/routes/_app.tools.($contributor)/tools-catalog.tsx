import { useState, useSyncExternalStore } from "react";
import { useNavigate, useSearchParams } from "react-router";

import CatalogueToolbar from "@/components/catalogue-toolbar";
import { entryKey, readableSearch } from "@/services/catalog/catalog-owners";
import { catalogService } from "@/services/catalog/catalog-service";
import type { CatalogCollection } from "@/services/catalog/catalog-types";

import ToolsCatalogCollectionCard from "./tools-catalog-collection-card";
import ToolsCatalogCollectionDetail from "./tools-catalog-collection-detail";

function subscribeToNothing() {
  return () => {};
}

const NODE_PARAM = "node";

interface ToolsCatalogProps {
  contributor?: string | null;
}

/** Shared and contributed tools keep their existing catalogue workflow. */
export default function ToolsCatalog({
  contributor = null,
}: ToolsCatalogProps) {
  const collections = catalogService.collections(contributor);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const hydrated = useSyncExternalStore(
    subscribeToNothing,
    () => true,
    () => false,
  );
  const selectedCollection = catalogService.findCollection(
    hydrated ? searchParams.get(NODE_PARAM) : null,
    contributor,
  );
  const visibleCollections = collections.filter((collection) =>
    catalogService.matchesCollectionQuery(collection, searchQuery),
  );

  function selectCollection(collection: CatalogCollection | null) {
    const next = new URLSearchParams(searchParams);

    if (collection) {
      next.set(NODE_PARAM, entryKey(collection.contributor, collection.id));
    } else {
      next.delete(NODE_PARAM);
    }

    // Opening a sheet does not move the reader: without this the router scrolls
    // the page back to the top, which a page that is long enough to scroll shows.
    navigate({ search: readableSearch(next) }, { preventScrollReset: true });
  }

  return (
    <section
      aria-labelledby="catalog-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <h2 id="catalog-title" className="sr-only">
        Tools
      </h2>

      <CatalogueToolbar
        base="/tools"
        contributor={contributor}
        contributors={catalogService.contributors().map((name) => ({
          name,
          count: catalogService.documentCount(name),
        }))}
        placeholder={
          contributor
            ? `Search @${contributor}'s tools...`
            : "Search tools and installers..."
        }
        counts={[
          {
            value: catalogService.documentCount(contributor),
            label: "documents",
          },
          { value: collections.length, label: "collections" },
        ]}
        searchQuery={searchQuery}
        onSearchQueryChange={setSearchQuery}
      />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6 sm:px-6 sm:py-8">
        {visibleCollections.length > 0 ? (
          <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {visibleCollections.map((collection) => (
              <ToolsCatalogCollectionCard
                key={collection.id}
                collection={collection}
                onSelect={selectCollection}
              />
            ))}
          </ul>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-card/80 px-6 py-16 text-center">
            <p className="text-sm font-medium text-zinc-800">
              No tool matches “{searchQuery}”.
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              Search checks tool names and their documentation.
            </p>
          </div>
        )}
      </div>

      <ToolsCatalogCollectionDetail
        collection={selectedCollection}
        onOpenChange={(open) => {
          if (!open) selectCollection(null);
        }}
      />
    </section>
  );
}
