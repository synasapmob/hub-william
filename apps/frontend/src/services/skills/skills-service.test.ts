import { describe, expect, it } from "vitest";

import { indexSkill } from "./skills-index";
import { skillsService } from "./skills-service";

describe("skills catalogue", () => {
  it("files each skill of a contributor under the folder it sits in", () => {
    const filed = skillsService
      .skills("synasapmob")
      .map((skill) => `${skill.category}/${skill.id}`);

    expect(filed).toEqual([
      "devops/cli-conventions",
      "frontend/frontend-convention",
      "frontend/mock-data",
      "workflow/linear-task-scope",
    ]);
    expect(
      skillsService
        .skills("oso95")
        .map((skill) => `${skill.category}/${skill.id}`),
    ).toEqual(["video/scroll-world"]);
    expect(
      skillsService
        .skills("vincentwei1021")
        .map((skill) => `${skill.category}/${skill.id}`),
    ).toEqual([
      "video/anything2explainer",
      "video/mg-styles-15",
      "video/video-shotcraft",
      "video/video-talkcraft",
    ]);
    expect(skillsService.contributors()).toEqual([
      "oso95",
      "synasapmob",
      "vincentwei1021",
    ]);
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
      { id: "workflow", label: "Workflow" },
    ]);
    // The three skills of vincentwei1021 are all in the one folder, `video`, which oso95 uses too.
    expect(
      skillsService.categories(skillsService.skills("vincentwei1021")),
    ).toEqual([{ id: "video", label: "Video" }]);
    expect(skillsService.categories(skillsService.skills())).toHaveLength(4);
    expect(skillsService.categories([])).toEqual([]);
  });

  it("titles a skill by its heading and describes it by its front matter", () => {
    const frontend = skillsService.findSkill(
      "frontend-convention",
      "synasapmob",
    );
    const scrollWorld = skillsService.findSkill("scroll-world", "oso95");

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
    expect(skillsService.findSkill("oso95/scroll-world")?.contributor).toBe(
      "oso95",
    );
    expect(skillsService.findSkill("synasapmob/scroll-world")).toBeNull();
  });

  it("matches a search on the title, the id, the category and the description", () => {
    const mockData = skillsService.findSkill("mock-data", "synasapmob")!;

    for (const query of ["mock data", "mock-data", "frontend", "picsum"]) {
      expect(skillsService.matchesQuery(mockData, query), query).toBe(true);
    }
    expect(skillsService.matchesQuery(mockData, "kubernetes")).toBe(false);
  });

  it("zips a skill's whole folder under its own name", () => {
    const skill = skillsService.findSkill("scroll-world", "oso95")!;

    expect(skillsService.archive(skill)).toEqual({
      name: "scroll-world.zip",
      url: `${window.location.origin}/skills/@oso95/scroll-world.zip`,
    });
    expect(skill.file).toMatchObject({
      name: "SKILL.md",
      path: "contributors/oso95/skills/video/scroll-world/SKILL.md",
      url: `${window.location.origin}/skills/@oso95/video/scroll-world/SKILL.md`,
    });
  });

  it("uses a skill's id once per owner, because an agent installs it by that name", () => {
    const ids = skillsService
      .skills()
      .map((skill) => `${skill.contributor}/${skill.id}`);

    expect(new Set(ids).size).toBe(ids.length);
  });

  it("gives a skill a video or an example session from its preview folder, and a text card nothing", () => {
    const skills = skillsService.skills();

    expect(
      skills.filter((skill) => skill.session).map((skill) => skill.id),
    ).toEqual([
      "cli-conventions",
      "frontend-convention",
      "mock-data",
      "linear-task-scope",
    ]);
    expect(
      skills.filter((skill) => skill.video).map((skill) => skill.id),
    ).toEqual(["anything2explainer", "scroll-world"]);
    expect(
      skillsService.findSkill("anything2explainer", "vincentwei1021")?.video,
    ).toBe(
      "https://github.com/user-attachments/assets/e2771c68-a28c-4459-ac5a-a5b685181eeb",
    );
    expect(skillsService.findSkill("scroll-world", "oso95")?.video).toBe(
      "https://github.com/user-attachments/assets/b08e641e-985b-4bd4-83ff-6750272d0c37",
    );
  });

  it("calls a skill by its folder name, unless its preview gives it a label", () => {
    expect(
      skillsService
        .skills("vincentwei1021")
        .map(({ id, label }) => [id, label]),
    ).toEqual([
      ["anything2explainer", "anything2-explainer"],
      ["mg-styles-15", "mg-styles-15"],
      ["video-shotcraft", "video-shotcraft"],
      ["video-talkcraft", "video-talkcraft"],
    ]);
  });

  it("has every example session load the skill it is an example of", () => {
    for (const skill of skillsService
      .skills()
      .filter((entry) => entry.session)) {
      expect(skill.session?.[0].kind, skill.id).toBe("prompt");
      expect(
        skill.session?.some(
          (step) => step.kind === "skill" && step.name === skill.id,
        ),
        skill.id,
      ).toBe(true);
    }
  });

  it("has a name that is its folder and a description for every skill, which is what Link skills finds it by", () => {
    for (const skill of skillsService.skills()) {
      expect(
        () => indexSkill(skill.file.path, skill.file.source),
        skill.id,
      ).not.toThrow();
    }
  });
});
