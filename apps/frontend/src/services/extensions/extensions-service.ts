import { sortedOwners } from "@/services/catalog/catalog-owners";
import {
  markdownSummary,
  markdownTitle,
} from "@/services/catalog/catalog-markdown";

/** One extension: a small app of its own that lives beside the tools. */
export interface Extension {
  id: string;
  /** The GitHub login of whoever contributed it, or `default` for one Hub William ships, which `contributors/default` holds. */
  contributor: string;
  title: string;
  /** What it does, in a sentence or two. */
  summary: string;
  /** Where its page is. */
  href: string;
}

/** The order the first extensions are listed in; the others follow, by name. */
const EXTENSION_IDS: readonly string[] = ["jobs", "auto-gplx"];

// An extension is one Markdown file, `contributors/<owner>/extensions/<id>/<id>.md`: its first heading is the title and its first paragraph the
// summary. Only the files directly in an extension folder are read, so its app, its installers and its tests are not bundled into the site.
const sources = import.meta.glob(
  "../../../../../contributors/*/extensions/*/*.md",
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
) as Record<string, string>;

function compareExtensions(left: Extension, right: Extension) {
  const leftIndex = EXTENSION_IDS.indexOf(left.id);
  const rightIndex = EXTENSION_IDS.indexOf(right.id);

  if (leftIndex !== -1 || rightIndex !== -1) {
    if (leftIndex === -1) return 1;
    if (rightIndex === -1) return -1;

    return leftIndex - rightIndex;
  }

  return left.id.localeCompare(right.id);
}

const extensions: Extension[] = Object.entries(sources)
  .flatMap(([path, source]) => {
    const [, owner, id, name] =
      /contributors\/([^/]+)\/extensions\/([^/]+)\/([^/]+)\.md$/.exec(path) ??
      [];

    // The file of an extension is named as its folder; another document beside it is not one.
    if (!owner || name !== id) return [];

    return [
      {
        id,
        contributor: owner,
        title: markdownTitle(source) ?? id,
        summary: markdownSummary(source, "An extension."),
        href: `/extensions/${id}`,
      },
    ];
  })
  .sort(compareExtensions);

class ExtensionsService {
  /**
   * List the extensions of every contributor, or of one
   */
  extensions(contributor: string | null = null) {
    if (contributor === null) return extensions;

    return extensions.filter(
      (extension) => extension.contributor === contributor,
    );
  }

  /**
   * List the contributors that have at least one extension, `default` first
   */
  contributors() {
    return sortedOwners(extensions.map((extension) => extension.contributor));
  }

  /**
   * Whether an extension's name, id or summary mention the query
   */
  matchesQuery(extension: Extension, query: string) {
    const term = query.trim().toLowerCase();

    return [extension.title, extension.id, extension.summary].some((value) =>
      value.toLowerCase().includes(term),
    );
  }
}

export const extensionsService = new ExtensionsService();
