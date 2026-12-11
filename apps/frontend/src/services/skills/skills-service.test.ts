import { describe, expect, it } from "vitest";

import { skillsService } from "./skills-service";

describe("skills catalogue", () => {
  it("files each skill of a contributor under the folder it sits in", () => {
    const filed = skillsService
      .skills("synasapmob")
      .map((skill) => `${skill.category}/${skill.id}`);

    expect(filed).toEqual([
      "devops/operator-cli",
      "frontend/frontend-convention",
      "frontend/mock-data",
      "video/scroll-world",
      "workflow/linear-task-scope",
    ]);
    expect(skillsService.contributors()).toContain("synasapmob");
    expect(skillsService.skills("missing-contributor")).toEqual([]);
  });

  it("lists every contributor's skills when no one is chosen", () => {
    expect(skillsService.skills().length).toBeGreaterThanOrEqual(
      skillsService.skills("synasapmob").length,
    );
  });

  it("makes a tab of each category folder, named as the folder is", () => {
    expect(
      skillsService.categories(skillsService.skills("synasapmob")),
    ).toEqual([
      { id: "devops", label: "Devops" },
      { id: "frontend", label: "Frontend" },
      { id: "video", label: "Video" },
      { id: "workflow", label: "Workflow" },
    ]);
    expect(skillsService.categories([])).toEqual([]);
  });

  it("titles a skill by its heading and describes it by its front matter", () => {
    const frontend = skillsService.findSkill(
      "frontend-convention",
      "synasapmob",
    );
    const scrollWorld = skillsService.findSkill("scroll-world", "synasapmob");

    expect(frontend?.title).toBe("Frontend conventions");
    expect(frontend?.summary).toMatch(/^Frontend conventions for React/);
    expect(scrollWorld?.summary).toMatch(
      /^Build an immersive scroll-scrubbed "fly through the world" landing page/,
    );
    expect(scrollWorld?.summary).not.toMatch(/^>|\n/);
  });

  it("finds a skill by id, case-insensitively, only among the chosen contributor's", () => {
    expect(skillsService.findSkill("MOCK-DATA", "synasapmob")?.id).toBe(
      "mock-data",
    );
    expect(
      skillsService.findSkill("mock-data", "missing-contributor"),
    ).toBeNull();
    expect(skillsService.findSkill(null)).toBeNull();
  });

  it("matches a search on the title, the id, the category and the description", () => {
    const mockData = skillsService.findSkill("mock-data", "synasapmob")!;

    for (const query of ["mock data", "mock-data", "frontend", "picsum"]) {
      expect(skillsService.matchesQuery(mockData, query), query).toBe(true);
    }
    expect(skillsService.matchesQuery(mockData, "kubernetes")).toBe(false);
  });

  it("zips a skill's whole folder under its own name", () => {
    const skill = skillsService.findSkill("scroll-world", "synasapmob")!;

    expect(skillsService.archive(skill)).toEqual({
      name: "scroll-world.zip",
      url: `${window.location.origin}/catalog/collections/synasapmob/skills/scroll-world.zip`,
    });
    expect(skill.file).toMatchObject({
      name: "SKILL.md",
      path: "contributors/synasapmob/skills/video/scroll-world/SKILL.md",
      url: `${window.location.origin}/catalog/contributors/synasapmob/skills/video/scroll-world/SKILL.md`,
    });
  });

  it("uses a skill's id once per owner, because an agent installs it by that name", () => {
    const ids = skillsService
      .skills()
      .map((skill) => `${skill.contributor}/${skill.id}`);

    expect(new Set(ids).size).toBe(ids.length);
  });
});
