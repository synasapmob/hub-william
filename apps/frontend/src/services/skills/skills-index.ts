import { markdownFrontMatter } from "../catalog/catalog-markdown.js";
import { skillLocation } from "./skills-paths.js";

/** What the site knows of a skill that Link skills needs to find it. */
export interface IndexedSkill {
  owner: string;
  category: string;
  /** Its folder, which is also its `name`: an agent installs it under that name. */
  skill: string;
  /** What it does and when to use it, on one line. */
  description: string;
}

/**
 * Read what a `SKILL.md` says of itself, or throw an error that names the file.
 *
 * A skill is found by its `name` and chosen by its `description`, so both are
 * required, and the name is the folder: `@owner/skill` is how it is asked for, and
 * it is the name it is installed under, so the two cannot differ. Shared with the
 * site build, which stops on a skill that is not valid, so it imports nothing from
 * the browser.
 */
export function indexSkill(path: string, source: string): IndexedSkill {
  const location = skillLocation(path);

  if (!location || location.file !== "SKILL.md") {
    throw new Error(`${path} is not the SKILL.md of a skill`);
  }

  const name = markdownFrontMatter(source, "name");
  const description = markdownFrontMatter(source, "description");

  if (!name) throw new Error(`${path} has no name in its front matter`);

  if (name !== location.skill) {
    throw new Error(
      `${path} is named "${name}" but its folder is "${location.skill}"; they must be the same`,
    );
  }

  if (!description) {
    throw new Error(`${path} has no description in its front matter`);
  }

  return {
    owner: location.owner,
    category: location.category,
    skill: location.skill,
    description: description.replace(/\s+/g, " "),
  };
}

/**
 * The index of the skills, as `catalog/skills.tsv`: a line for each skill, its
 * `@owner/skill`, its category and its description, separated by tabs. It is text
 * and not JSON so that Link skills, which is a Bash script, can read it.
 */
export function skillsIndexTsv(skills: readonly IndexedSkill[]) {
  return `${[...skills]
    .sort((left, right) =>
      `${left.owner}/${left.skill}`.localeCompare(
        `${right.owner}/${right.skill}`,
      ),
    )
    .map(
      (skill) =>
        `@${skill.owner}/${skill.skill}\t${skill.category}\t${skill.description}`,
    )
    .join("\n")}\n`;
}
