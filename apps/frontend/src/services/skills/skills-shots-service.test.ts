import { describe, expect, it } from "vitest";

import { skillsService } from "./skills-service";
import { skillsShotsService, type LibrarySkill } from "./skills-shots-service";

// The library of video-shotcraft, which the site holds in its folder.
const skill = skillsService
  .skills("vincentwei1021")
  .find((candidate) => candidate.id === "video-shotcraft") as LibrarySkill;

describe("skills shots service", () => {
  it("is declared by the preview of a skill", () => {
    expect(skill.library.clips).toMatch(/^https:\/\//);
  });

  it("reads the shots of a skill from its folder, in the order of its categories", async () => {
    const { shots, categories } = await skillsShotsService.library(skill);

    expect(shots).toHaveLength(124);
    expect(categories).toHaveLength(10);
    expect(categories[0]).toEqual({
      id: "opening",
      label: "Opening & Brand",
      count: 11,
    });
    expect(categories.reduce((total, { count }) => total + count, 0)).toBe(124);
    // Ordered by category, then by name, and a shot knows the skill it belongs to.
    expect(shots[0].category).toBe("opening");
    expect(shots.at(-1)?.category).toBe("outro");
    expect(shots[0].skill).toBe(skill);
    expect(shots[0].video).toMatch(
      new RegExp(`^${skill.library.clips}/[\\w-]+\\.mp4$`),
    );
  });

  it("names a shot that two libraries have by the skill of the second, and finds each by it", async () => {
    const libraries = await Promise.all(
      skillsService
        .skills("vincentwei1021")
        .filter((entry): entry is LibrarySkill => entry.library !== undefined)
        .map((entry) => skillsShotsService.library(entry)),
    );
    const shots = libraries.flatMap((library) => library.shots);
    const [first, second] = shots.filter(
      (shot) => shot.name === "flying-words",
    );

    expect(first.skill.id).toBe("video-shotcraft");
    expect(second.skill.id).toBe("video-talkcraft");
    // A bare name is the first library's, as it was when it was the only library.
    expect(skillsShotsService.reference(shots, first)).toBe("flying-words");
    expect(skillsShotsService.reference(shots, second)).toBe(
      "video-talkcraft/flying-words",
    );
    expect(skillsShotsService.find(shots, "flying-words")).toBe(first);
    expect(skillsShotsService.find(shots, "video-talkcraft/flying-words")).toBe(
      second,
    );
    expect(
      skillsShotsService.find(shots, "video-talkcraft/flying-words.md"),
    ).toBe(second);
  });

  it("refuses a skill that has no library in its folder", async () => {
    await expect(
      skillsShotsService.library({
        ...skill,
        id: "nowhere",
      }),
    ).rejects.toThrow(/is not in this repository/);
  });

  it("gives an agent the address where the site publishes the recipe of a shot", async () => {
    const { shots } = await skillsShotsService.library(skill);
    const shot = shots.find(({ name }) => name === "autolayout-gap-dial")!;

    expect(skillsShotsService.recipeUrl(shot, "https://hub.example")).toBe(
      "https://hub.example/skills/@vincentwei1021/video/video-shotcraft/references/shots/interaction/autolayout-gap-dial.md",
    );
  });

  it("finds a shot by its name or by the name of its file, and matches what a reader types", async () => {
    const { shots } = await skillsShotsService.library(skill);

    expect(skillsShotsService.find(shots, "autolayout-gap-dial.md")?.name).toBe(
      "autolayout-gap-dial",
    );
    expect(skillsShotsService.find(shots, "autolayout-gap-dial")?.name).toBe(
      "autolayout-gap-dial",
    );
    expect(
      skillsShotsService.find(shots, "video-shotcraft/autolayout-gap-dial")
        ?.name,
    ).toBe("autolayout-gap-dial");
    expect(skillsShotsService.find(shots, "nowhere")).toBeNull();
    expect(skillsShotsService.find(shots, null)).toBeNull();
    expect(
      skillsShotsService.matchesQuery(
        shots[0],
        ` ${shots[0].name.toUpperCase()} `,
      ),
    ).toBe(true);
    expect(
      skillsShotsService.matchesQuery(shots[0], "zzz-no-shot-says-this"),
    ).toBe(false);
  });
});
