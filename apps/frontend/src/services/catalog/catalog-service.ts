import {
  collectionIdForPath,
  collectionPresentation,
  compareCollectionIds,
  listedCatalogPaths,
} from "./catalog-collections";
import type {
  CatalogArchive,
  CatalogCollection,
  CatalogCollectionFile,
} from "./catalog-types";

export const GITHUB_REPOSITORY_URL =
  "https://github.com/synasapmob/hub-william";
const PUBLISHED_SITE_ORIGIN = "https://hub-william.site";

// Every file of a tool folder, but not what sits there for the repository and not for the catalogue: the installers of the default tools (the site
// serves them at its root, see collectionIdForPath), the tests of any script, and what Python leaves behind.
const sources = import.meta.glob(
  [
    "../../../../../contributors/*/tools/**/*",
    "!../../../../../contributors/default/tools/{gateway,omp,opencode,download-reel}/**/*.{py,sh}",
    "!../../../../../contributors/*/tools/**/*_test.py",
    "!../../../../../contributors/*/tools/**/__pycache__/**",
  ],
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
) as Record<string, string>;

function siteAssetUrl(path: string, requestedOrigin?: string) {
  const origin =
    requestedOrigin ??
    (typeof window === "undefined"
      ? PUBLISHED_SITE_ORIGIN
      : window.location.origin);
  return `${origin}${import.meta.env.BASE_URL}${path.replace(/^\/+/, "")}`;
}

function summaryFromSource(source: string) {
  return (
    source
      .replace(/^---\n[\s\S]*?\n---\n/, "")
      .replace(/^#\s+.+\n/, "")
      .split(/\n\s*\n/)
      .map((block) => block.trim())
      .find(
        (block) => block && !/^(#{1,6}\s|\||```|[-*]\s|\d+\.\s|`)/.test(block),
      )
      ?.replace(/\s+/g, " ") ?? "Tool documentation."
  );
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
          title: /^#\s+(.+)$/m.exec(source)?.[1],
          description: summaryFromSource(source),
        }
      : scriptComment(source);
    return {
      path: normalized,
      url: siteAssetUrl(`catalog/${normalized}`),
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
      contributor: owner === "default" ? null : owner,
      ...collectionPresentation(id),
      files,
    };
  })
  .sort((left, right) => compareCollectionIds(left.id, right.id));

class CatalogService {
  readonly publishedSiteOrigin = PUBLISHED_SITE_ORIGIN;

  /**
   * List the tool collections of the shared catalogue, or of one contributor
   */
  collections(contributor: string | null = null) {
    return tools.filter((tool) => tool.contributor === contributor);
  }

  /**
   * Find a collection by id, case-insensitively
   */
  findCollection(id: string | null, contributor: string | null = null) {
    return (
      this.collections(contributor).find(
        (tool) => tool.id === id?.toLowerCase(),
      ) ?? null
    );
  }

  /**
   * List the contributors that published at least one collection
   */
  contributors() {
    return [
      ...new Set(
        tools
          .map((tool) => tool.contributor)
          .filter((name): name is string => name !== null),
      ),
    ].sort();
  }

  /**
   * Count the Markdown documents of the shared catalogue, or of one contributor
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
        `catalog/collections/${collection.contributor ?? "default"}/tools/${collection.id}.zip`,
      ),
    };
  }

  gatewayInstallerUrl(origin?: string) {
    return siteAssetUrl("install.sh", origin);
  }

  openCodeInstallerUrl(origin?: string) {
    return siteAssetUrl("opencode.py", origin);
  }

  ompInstallerUrl(origin?: string) {
    return siteAssetUrl("omp.py", origin);
  }

  downloadReelScriptUrl(origin?: string) {
    return siteAssetUrl("download-reel.sh", origin);
  }

  /**
   * The published script that builds the Auto GPLX app on a Mac
   */
  autoGplxInstallerUrl(origin?: string) {
    return siteAssetUrl("auto-gplx.sh", origin);
  }

  /**
   * The published script that installs the Auto GPLX app on Windows
   */
  autoGplxWindowsInstallerUrl(origin?: string) {
    return siteAssetUrl("auto-gplx-windows.ps1", origin);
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
   * The published script that installs, or removes, the shared skills
   */
  linkSkillsScriptUrl(script: "link.sh" | "unlink.sh", origin?: string) {
    return siteAssetUrl(
      `catalog/contributors/synasapmob/tools/link-skills/${script}`,
      origin,
    );
  }

  /**
   * The published script that browses and manages the agents' memory
   */
  memoryScriptUrl(origin?: string) {
    return siteAssetUrl(
      "catalog/contributors/synasapmob/tools/memory/memory.py",
      origin,
    );
  }

  /**
   * The published script that collects IT jobs into a spreadsheet
   */
  jobCrawlerScriptUrl(origin?: string) {
    return siteAssetUrl(
      "catalog/contributors/default/tools/job-crawler/job-crawler.py",
      origin,
    );
  }
}

export const catalogService = new CatalogService();
