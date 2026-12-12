import { describe, expect, it } from "vitest";

import { indexSkill, skillsIndexTsv } from "./skills-index";

const PATH = "contributors/alice/skills/devops/deploy/SKILL.md";

function skill(front: string) {
  return `---\n${front}\n---\n\n# Deploy\n`;
}

describe("indexSkill", () => {
  it("reads who owns a skill, where it is filed, its name and what it says it is for, on one line", () => {
    expect(
      indexSkill(
        PATH,
        skill("name: deploy\ndescription: >\n  Ship a build\n  to staging."),
      ),
    ).toEqual({
      owner: "alice",
      category: "devops",
      skill: "deploy",
      description: "Ship a build to staging.",
    });
  });

  it("stops on a skill with no name, no description, or a name that is not its folder, naming the file", () => {
    expect(() => indexSkill(PATH, skill("description: Ship it."))).toThrow(
      new RegExp(`^${PATH} has no name`),
    );
    expect(() => indexSkill(PATH, skill("name: deploy"))).toThrow(
      new RegExp(`^${PATH} has no description`),
    );
    expect(() =>
      indexSkill(PATH, skill("name: ship\ndescription: Ship it.")),
    ).toThrow(/is named "ship" but its folder is "deploy"/);
    expect(() => indexSkill(PATH, "# Deploy\n\nNo front matter.\n")).toThrow(
      /has no name/,
    );
  });

  it("only takes the SKILL.md of a skill", () => {
    for (const path of [
      "contributors/alice/skills/devops/deploy/README.md",
      "contributors/alice/skills/rules/AGENTS.md",
      "contributors/alice/tools/deploy/SKILL.md",
    ]) {
      expect(
        () => indexSkill(path, skill("name: deploy\ndescription: x")),
        path,
      ).toThrow(/is not the SKILL.md of a skill/);
    }
  });
});

describe("skillsIndexTsv", () => {
  it("is a line for each skill, @owner/skill first, sorted, with tabs between the columns", () => {
    const tsv = skillsIndexTsv([
      { owner: "bob", category: "devops", skill: "deploy", description: "B." },
      { owner: "alice", category: "video", skill: "clip", description: "A." },
    ]);

    expect(tsv).toBe("@alice/clip\tvideo\tA.\n@bob/deploy\tdevops\tB.\n");
    expect(
      tsv
        .split("\n")
        .every((row) => row.split("\t").length === 3 || row === ""),
    ).toBe(true);
  });
});
