import { useQueries } from "@tanstack/react-query";

import type { Skill } from "@/services/skills/skills-service";
import {
  skillsShotsService,
  type LibrarySkill,
  type ShotCategory,
} from "@/services/skills/skills-shots-service";

/**
 * The shots of the skills that are libraries, read once each. They are files of
 * this repository, so never stale, and a page that lists none asks for nothing.
 */
export function useShotsLibraries(skills: readonly Skill[]) {
  return useQueries({
    queries: skills
      .filter((skill): skill is LibrarySkill => skill.library !== undefined)
      .map((skill) => ({
        queryKey: ["skills-shots", "library", skill.contributor, skill.id],
        queryFn: () => skillsShotsService.library(skill),
        staleTime: Number.POSITIVE_INFINITY,
      })),
    combine: (results) => {
      const categories = new Map<string, ShotCategory>();

      for (const category of results.flatMap(
        ({ data }) => data?.categories ?? [],
      )) {
        const known = categories.get(category.id);

        categories.set(category.id, {
          ...category,
          count: (known?.count ?? 0) + category.count,
        });
      }

      return {
        shots: results.flatMap(({ data }) => data?.shots ?? []),
        categories: [...categories.values()],
        isPending: results.some(({ isPending }) => isPending),
        isError: results.some(({ isError }) => isError),
      };
    },
  });
}
