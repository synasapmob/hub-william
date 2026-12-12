export interface SkillLocation {
  owner: string;
  /** The folder the skill is filed under, which is the tab it appears in. */
  category: string;
  skill: string;
  /** The path of the file inside the skill folder. */
  file: string;
}

/**
 * Where a file of a skill sits: `contributors/<owner>/skills/<category>/<skill>/<file…>`.
 *
 * A path with no skill folder in it, such as the shared `skills/rules/AGENTS.md`,
 * belongs to no skill. Shared with the site build (`scripts/vite/catalog-endpoint.ts`
 * and `react-router.config.ts`), so it imports nothing from the browser.
 */
export function skillLocation(path: string): SkillLocation | null {
  const segments = path.replace(/^\/+/, "").split("/");

  if (
    segments[0] !== "contributors" ||
    segments[2] !== "skills" ||
    segments.length < 6 ||
    segments.some((segment) => segment.startsWith(".")) ||
    segments.includes("__pycache__")
  )
    return null;

  const [, owner, , category, skill, ...file] = segments;

  return { owner, category, skill, file: file.join("/") };
}

/**
 * Whether a file is in the `preview` folder of a skill, where the site finds the
 * video and example session it shows. It is for the page, not for the agent that
 * installs the skill, so the build leaves it out of the zips and Link skills
 * does not install it.
 */
export function isSkillPreviewFile(path: string) {
  return skillLocation(path)?.file.startsWith("preview/") ?? false;
}

/** A category is named by its folder, so `front-end` reads as "Front end". */
export function skillCategoryLabel(category: string) {
  const words = category.replace(/[-_]/g, " ");

  return words.charAt(0).toUpperCase() + words.slice(1);
}
