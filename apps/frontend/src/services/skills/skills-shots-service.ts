import { z } from "zod";

import { catalogAddress } from "@/services/catalog/catalog-addresses";

import type { Skill } from "./skills-service";
import type { SkillLibrary } from "./skills-preview";

/** A skill that is a library of references: its shots are what the pages list. */
export type LibrarySkill = Skill & { library: SkillLibrary };

export interface Shot {
  name: string;
  category: string;
  summary: string;
  use: string;
  duration: string;
  energy: string;
  /** Where its recipe is in the folder of its skill, such as `references/shots/effects/<shot>.md`. */
  source: string;
  video: string;
  /** The skill it belongs to, which is what gets installed. */
  skill: LibrarySkill;
}

export interface ShotCategory {
  id: string;
  label: string;
  count: number;
}

export interface ShotsLibrary {
  shots: Shot[];
  categories: ShotCategory[];
}

/** `gallery/api/library.json` of the skill: the cards of its gallery and its categories. */
const indexSchema = z.object({
  categories: z.record(z.string(), z.object({ en: z.string() })),
  cards: z.array(
    z.object({
      name: z.string().min(1),
      category: z.string().min(1),
      summary: z.string(),
      use: z.string(),
      duration: z.string(),
      energy: z.string(),
      source: z.string().min(1),
      styles: z.array(z.object({ key: z.string().min(1) })).min(1),
    }),
  ),
});

// The index of a library is in the folder of its skill, which the site publishes
// and zips. It is imported when a page asks for it, as a chunk of its own and not
// bundled with the page. The recipes it lists are not read at all: they are
// published files, which a sheet gives the address of.
const sources = import.meta.glob(
  "../../../../../contributors/*/skills/*/*/gallery/api/library.json",
  { query: "?raw", import: "default" },
) as Record<string, () => Promise<string>>;

const loaders = new Map(
  Object.entries(sources).map(([path, load]) => [
    path.replace(/^.*\/contributors\//, "contributors/"),
    load,
  ]),
);

/** The path of a file of a skill, from the root of the repository. */
function pathOf(skill: Skill, file: string) {
  return `contributors/${skill.contributor}/skills/${skill.category}/${skill.id}/${file}`;
}

async function read(path: string) {
  const load = loaders.get(path);

  if (!load) throw new Error(`${path} is not in this repository.`);

  return load();
}

export const skillsShotsService = {
  /** The shots of a skill, in the order of its categories, and the categories that have one. */
  async library(skill: LibrarySkill): Promise<ShotsLibrary> {
    const { categories, cards } = indexSchema.parse(
      JSON.parse(await read(pathOf(skill, "gallery/api/library.json"))),
    );
    const order = Object.keys(categories);
    const shots = cards
      .map((card) => ({
        name: card.name,
        category: card.category,
        summary: card.summary,
        use: card.use,
        duration: card.duration,
        energy: card.energy,
        source: card.source,
        video: `${skill.library.clips}/${card.styles[0].key}.mp4`,
        skill,
      }))
      .sort(
        (a, b) =>
          order.indexOf(a.category) - order.indexOf(b.category) ||
          a.name.localeCompare(b.name),
      );

    return {
      shots,
      categories: order
        .map((id) => ({
          id,
          label: categories[id].en,
          count: shots.filter((shot) => shot.category === id).length,
        }))
        .filter(({ count }) => count > 0),
    };
  },

  /** Where an agent that has not installed the skill reads the recipe of a shot: the file the build publishes. */
  recipeUrl(shot: Shot, siteOrigin: string) {
    return `${siteOrigin}/${catalogAddress(pathOf(shot.skill, shot.source))}`;
  },

  /**
   * A shot is asked for as `name`, or as `name.md`, the file of its recipe. Two
   * libraries can have a shot of one name, and then the second is asked for as
   * `<skill>/<name>`; a bare name is the first library's, as it always was.
   */
  find(shots: readonly Shot[], reference: string | null) {
    const asked = reference?.replace(/\.md$/, "");

    return (
      shots.find((shot) => `${shot.skill.id}/${shot.name}` === asked) ??
      shots.find((shot) => shot.name === asked) ??
      null
    );
  },

  /** What the address names a shot by: its name, unless an earlier library has a shot of that name. */
  reference(shots: readonly Shot[], shot: Shot) {
    return shots.find(({ name }) => name === shot.name) === shot
      ? shot.name
      : `${shot.skill.id}/${shot.name}`;
  },

  /** Whether what a reader typed is in the name of a shot, what it does or when to use it. */
  matchesQuery(shot: Shot, query: string) {
    return `${shot.name} ${shot.summary} ${shot.use}`
      .toLowerCase()
      .includes(query.trim().toLowerCase());
  },
};
