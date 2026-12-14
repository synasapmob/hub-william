import {
  markdownFrontMatter,
  markdownSummary,
  markdownTitle,
} from "@/services/catalog/catalog-markdown";
import {
  catalogAddress,
  skillArchiveAddress,
  skillsBundleAddress,
} from "@/services/catalog/catalog-addresses";
import {
  matchesEntryKey,
  sortedOwners,
} from "@/services/catalog/catalog-owners";
import { siteAssetUrl } from "@/services/catalog/catalog-service";
import type {
  CatalogArchive,
  CatalogCollectionFile,
} from "@/services/catalog/catalog-types";

import { skillCategoryLabel, skillLocation } from "./skills-paths";
import {
  parseSkillPreview,
  type SessionStep,
  type SkillLibrary,
} from "./skills-preview";

/** One skill: a folder with a `SKILL.md` that an agent reads, filed under a category. */
export interface Skill {
  /** The name of its folder, which an agent installs it as, so it is unique within an owner. */
  id: string;
  /** The folder it is filed under, which is the tab it appears in. */
  category: string;
  categoryLabel: string;
  /** The GitHub login of whoever contributed it, or `default` for one Hub William ships, which `contributors/default` holds. */
  contributor: string;
  title: string;
  /** What the choice of skills of an owner calls it: its folder name, unless `preview/preview.json` gives another. */
  label: string;
  /** What it does and when an agent should use it. */
  summary: string;
  /** Its `SKILL.md`. */
  file: CatalogCollectionFile;
  /** Where its video is hosted, when it has one: the card plays it when hovered. */
  video?: string;
  /** An example session in the look of Claude Code, when it has one. A skill with neither is a text card. */
  session?: SessionStep[];
  /** Its clips, when it is a library of references: its card is then not listed, and they are. */
  library?: SkillLibrary;
}

export interface SkillCategory {
  id: string;
  label: string;
}

// A skill is `contributors/<owner>/skills/<category>/<skill>/SKILL.md`. Only that file is bundled into the site: the rest of the folder (references,
// scripts, a licence) is published and zipped by the build (`scripts/vite/catalog-endpoint.ts`), so a skill with a large reference does not grow the site.
const sources = import.meta.glob(
  "../../../../../contributors/*/skills/*/*/SKILL.md",
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
) as Record<string, string>;

// What a skill shows beside its text is `preview/preview.json` in its folder. It is read here and not left to the build, because the page needs it; it
// is small, and it is not in the zip of the skill (see `isSkillPreviewFile`). One that is wrong stops the build and names the file.
const previewSources = import.meta.glob(
  "../../../../../contributors/*/skills/*/*/preview/preview.json",
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
) as Record<string, string>;

const previews = new Map(
  Object.entries(previewSources).flatMap(([path, source]) => {
    const repositoryPath = path.replace(/^.*\/contributors\//, "contributors/");
    const location = skillLocation(repositoryPath);

    if (!location) return [];

    return [
      [
        `${location.owner}/${location.category}/${location.skill}`,
        parseSkillPreview(source, repositoryPath),
      ] as const,
    ];
  }),
);

const skills: Skill[] = Object.entries(sources)
  .flatMap(([path, source]) => {
    const repositoryPath = path.replace(/^.*\/contributors\//, "contributors/");
    const location = skillLocation(repositoryPath);

    if (!location) return [];

    const { owner, category, skill: id } = location;
    const title = markdownTitle(source) ?? id;
    const summary =
      markdownFrontMatter(source, "description") ??
      markdownSummary(source, "A skill.");
    const preview = previews.get(`${owner}/${category}/${id}`);

    return [
      {
        id,
        category,
        categoryLabel: skillCategoryLabel(category),
        contributor: owner,
        title,
        label: preview?.label ?? id,
        summary,
        video: preview?.video,
        session: preview?.session,
        library: preview?.library,
        file: {
          path: repositoryPath,
          url: siteAssetUrl(catalogAddress(repositoryPath) ?? repositoryPath),
          name: "SKILL.md",
          title: "SKILL.md",
          description: "The instructions an agent reads to use this skill.",
          source,
        },
      },
    ];
  })
  .sort(
    (left, right) =>
      left.category.localeCompare(right.category) ||
      left.id.localeCompare(right.id),
  );

class SkillsService {
  /**
   * List the skills of every contributor, or of one
   */
  skills(contributor: string | null = null) {
    if (contributor === null) return skills;

    return skills.filter((skill) => skill.contributor === contributor);
  }

  /**
   * List the categories that hold at least one of the given skills, by name
   */
  categories(list: readonly Skill[]): SkillCategory[] {
    return [...new Map(list.map((skill) => [skill.category, skill])).values()]
      .map((skill) => ({ id: skill.category, label: skill.categoryLabel }))
      .sort((left, right) => left.label.localeCompare(right.label));
  }

  /**
   * List the contributors that have at least one skill, `default` first
   */
  contributors() {
    return sortedOwners(skills.map((skill) => skill.contributor));
  }

  /**
   * Find a skill by `<owner>/<id>`, or by a bare id, case-insensitively
   */
  findSkill(key: string | null, contributor: string | null = null) {
    if (key === null) return null;

    return (
      this.skills(contributor).find((skill) => matchesEntryKey(skill, key)) ??
      null
    );
  }

  /**
   * Whether a skill's title, id, category or description mention the query
   */
  matchesQuery(skill: Skill, query: string) {
    const term = query.trim().toLowerCase();

    return [skill.title, skill.id, skill.categoryLabel, skill.summary].some(
      (value) => value.toLowerCase().includes(term),
    );
  }

  /**
   * Describe the downloadable archive of a skill: the whole folder, under its own name
   */
  archive(skill: Skill): CatalogArchive {
    return {
      name: `${skill.id}.zip`,
      url: siteAssetUrl(skillArchiveAddress(skill.contributor, skill.id)),
    };
  }

  /**
   * Describe the downloadable archive of every skill of a contributor, and the shared rules beside them, which Link skills installs
   */
  bundle(contributor: string): CatalogArchive {
    return {
      name: "skills.zip",
      url: siteAssetUrl(skillsBundleAddress(contributor)),
    };
  }
}

export const skillsService = new SkillsService();
