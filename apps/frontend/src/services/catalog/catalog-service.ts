import { catalogAddress, toolArchiveAddress } from "./catalog-addresses";
import { matchesEntryKey, sortedOwners } from "./catalog-owners";
import {
  collectionIdForPath,
  collectionPresentation,
  compareCollectionIds,
  listedCatalogPaths,
} from "./catalog-collections";
import { markdownSummary, markdownTitle } from "./catalog-markdown";
import type {
  CatalogArchive,
  CatalogCollection,
  CatalogCollectionFile,
} from "./catalog-types";

export const GITHUB_REPOSITORY_URL =
  "https://github.com/synasapmob/hub-william";
const PUBLISHED_SITE_ORIGIN = "https://hub-william.site";

// Every file of a tool folder, but not what sits there for the repository and not for the catalogue: the installers of the tools that the site
// serves at its root (see collectionIdForPath), the tests of any script, and what Python leaves behind.
const sources = import.meta.glob(
  [
    "../../../../../contributors/*/tools/**/*",
    "!../../../../../contributors/default/tools/{gateway,omp,opencode}/**/*.{py,sh}",
    "!../../../../../contributors/synasapmob/tools/download-reel/**/*.{py,sh}",
    "!../../../../../contributors/*/tools/**/*_test.py",
    "!../../../../../contributors/*/tools/**/__pycache__/**",
  ],
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
) as Record<string, string>;

export function siteAssetUrl(path: string, requestedOrigin?: string) {
  const origin =
    requestedOrigin ??
    (typeof window === "undefined"
      ? PUBLISHED_SITE_ORIGIN
      : window.location.origin);
  return `${origin}${import.meta.env.BASE_URL}${path.replace(/^\/+/, "")}`;
}

/** A script documents itself in its leading comment: first line the title, first paragraph the description. */
function scriptComment(source: string) {
  const lines: string[] = [];
  for (const line of source.split("\n")) {
    if (line.startsWith("#!")) continue;
    if (!line.startsWith("#")) break;
    lines.push(line.replace(/^#\s?/, ""));
  }

  const [title, ...rest] = lines;
  const description = rest
    .join("\n")
    .trim()
    .split(/\n\s*\n/)[0];
  return {
    title: title || undefined,
    description: description
      ? description.replace(/\s+/g, " ")
      : "Source file.",
  };
}

const toolFiles: CatalogCollectionFile[] = Object.entries(sources)
  .filter(
    ([path]) =>
      collectionIdForPath(
        path.replace(/^.*\/contributors\//, "contributors/"),
      ) !== null,
  )
  .map(([path, source]) => {
    const normalized = path.replace(/^.*\/contributors\//, "contributors/");
    const name = normalized.split("/").at(-1) ?? normalized;
    const { title = name, description } = name.endsWith(".md")
      ? {
          title: markdownTitle(source),
          description: markdownSummary(source, "Tool documentation."),
        }
      : scriptComment(source);
    return {
      path: normalized,
      url: siteAssetUrl(catalogAddress(normalized) ?? normalized),
      name,
      title,
      description,
      source,
    };
  })
  .sort((left, right) => left.path.localeCompare(right.path));

const listedPaths = new Set(
  listedCatalogPaths(toolFiles.map((file) => file.path)),
);

const collectionFilesByOwner = new Map<string, CatalogCollectionFile[]>();
for (const file of toolFiles.filter((entry) => listedPaths.has(entry.path))) {
  const key = `${file.path.split("/")[1]}/${collectionIdForPath(file.path)}`;
  const files = collectionFilesByOwner.get(key) ?? [];
  files.push(file);
  collectionFilesByOwner.set(key, files);
}

const tools: CatalogCollection[] = [...collectionFilesByOwner.entries()]
  .map(([key, files]) => {
    const [owner, id] = key.split("/");
    return {
      id,
      contributor: owner,
      ...collectionPresentation(id),
      files,
    };
  })
  .sort((left, right) => compareCollectionIds(left.id, right.id));

class CatalogService {
  readonly publishedSiteOrigin = PUBLISHED_SITE_ORIGIN;

  /**
   * List the tool collections of every contributor, or of one: `default` is the
   * owner of what Hub William ships, and is one like the others
   */
  collections(contributor: string | null = null) {
    if (contributor === null) return tools;

    return tools.filter((tool) => tool.contributor === contributor);
  }

  /**
   * Find a collection by `<owner>/<id>`, or by a bare id, case-insensitively
   */
  findCollection(key: string | null, contributor: string | null = null) {
    if (key === null) return null;

    return (
      this.collections(contributor).find((tool) =>
        matchesEntryKey(tool, key),
      ) ?? null
    );
  }

  /**
   * List the contributors that published at least one collection, `default` first
   */
  contributors() {
    return sortedOwners(tools.map((tool) => tool.contributor));
  }

  /**
   * Count the Markdown documents of every contributor, or of one
   */
  documentCount(contributor: string | null = null) {
    return this.collections(contributor)
      .flatMap((tool) => tool.files)
      .filter((file) => file.path.endsWith(".md")).length;
  }

  /**
   * Whether a collection's label, summary or files mention the query
   */
  matchesCollectionQuery(collection: CatalogCollection, query: string) {
    const term = query.trim().toLowerCase();
    return [
      collection.label,
      collection.summary,
      ...collection.files.flatMap((file) => [
        file.path,
        file.title,
        file.description,
      ]),
    ].some((value) => value.toLowerCase().includes(term));
  }

  /**
   * List the files of a collection
   */
  collectionFiles(collection: CatalogCollection) {
    return collection.files;
  }

  /**
   * Describe the downloadable archive of a collection
   */
  collectionArchive(collection: CatalogCollection): CatalogArchive {
    return {
      name: `${collection.id}.zip`,
      url: siteAssetUrl(
        toolArchiveAddress(collection.contributor, collection.id),
      ),
    };
  }

  gatewayInstallerUrl(origin?: string) {
    return siteAssetUrl("tools/@default/gateway.sh", origin);
  }

  openCodeInstallerUrl(origin?: string) {
    return siteAssetUrl("tools/@default/opencode.py", origin);
  }

  ompInstallerUrl(origin?: string) {
    return siteAssetUrl("tools/@default/omp.py", origin);
  }

  downloadReelScriptUrl(origin?: string) {
    return siteAssetUrl("tools/@synasapmob/download-reel.sh", origin);
  }

  /**
   * The published script that builds the Auto GPLX app on a Mac
   */
  autoGplxInstallerUrl(origin?: string) {
    return siteAssetUrl("extensions/@default/auto-gplx.sh", origin);
  }

  /**
   * The published script that installs the Auto GPLX app on Windows
   */
  autoGplxWindowsInstallerUrl(origin?: string) {
    return siteAssetUrl("extensions/@default/auto-gplx-windows.ps1", origin);
  }

  /**
   * The file that the Download for Windows button of the Auto GPLX page gives:
   * the zip of the GitHub release tagged `auto-gplx-windows`. It is the tag and
   * not `latest`, so no other release of the repository can answer for it.
   */
  autoGplxWindowsDownloadUrl() {
    return `${GITHUB_REPOSITORY_URL}/releases/download/auto-gplx-windows/auto-gplx-windows.zip`;
  }

  /**
   * The published script that installs, or removes, the skills of every contributor
   */
  linkSkillsScriptUrl(script: "link.sh" | "unlink.sh", origin?: string) {
    return siteAssetUrl(`tools/@synasapmob/link-skills/${script}`, origin);
  }

  /**
   * The published script that browses and manages the agents' memory
   */
  memoryScriptUrl(origin?: string) {
    return siteAssetUrl("tools/@synasapmob/memory/memory.py", origin);
  }

  /**
   * The published script that collects IT jobs into a spreadsheet
   */
  jobCrawlerScriptUrl(origin?: string) {
    return siteAssetUrl("tools/@default/job-crawler/job-crawler.py", origin);
  }
}

export const catalogService = new CatalogService();
