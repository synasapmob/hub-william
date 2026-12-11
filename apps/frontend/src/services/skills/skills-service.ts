import {
  markdownFrontMatter,
  markdownSummary,
  markdownTitle,
} from "@/services/catalog/catalog-markdown";
import { siteAssetUrl } from "@/services/catalog/catalog-service";
import type {
  CatalogArchive,
  CatalogCollectionFile,
} from "@/services/catalog/catalog-types";

import { skillCategoryLabel, skillLocation } from "./skills-paths";

/** One skill: a folder with a `SKILL.md` that an agent reads, filed under a category. */
export interface Skill {
  /** The name of its folder, which an agent installs it as, so it is unique within an owner. */
  id: string;
  /** The folder it is filed under, which is the tab it appears in. */
  category: string;
  categoryLabel: string;
  /** The GitHub login of whoever contributed it, or null for a shared one, which `contributors/default` holds. */
  contributor: string | null;
  title: string;
  /** What it does and when an agent should use it. */
  summary: string;
  /** Its `SKILL.md`. */
  file: CatalogCollectionFile;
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

    return [
      {
        id,
        category,
        categoryLabel: skillCategoryLabel(category),
        contributor: owner === "default" ? null : owner,
        title,
        summary,
        file: {
          path: repositoryPath,
          url: siteAssetUrl(`catalog/${repositoryPath}`),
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
   * List every skill, or those of one contributor. A skill's page is read for
   * its whole catalogue, so there is no shared-only list to ask for.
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
   * List the contributors that have at least one skill
   */
  contributors() {
    return [
      ...new Set(
        skills
          .map((skill) => skill.contributor)
          .filter((name): name is string => name !== null),
      ),
    ].sort();
  }

  /**
   * Find a skill by id, case-insensitively
   */
  findSkill(id: string | null, contributor: string | null = null) {
    return (
      this.skills(contributor).find(
        (skill) => skill.id === id?.toLowerCase(),
      ) ?? null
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
      url: siteAssetUrl(
        `catalog/collections/${skill.contributor ?? "default"}/skills/${skill.id}.zip`,
      ),
    };
  }

  /**
   * Describe the downloadable archive of every skill of a contributor, and the shared rules beside them, which Link skills installs
   */
  bundle(contributor: string): CatalogArchive {
    return {
      name: "skills.zip",
      url: siteAssetUrl(`catalog/collections/${contributor}/skills.zip`),
    };
  }
}

export const skillsService = new SkillsService();
