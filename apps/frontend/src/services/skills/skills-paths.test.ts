import { describe, expect, it } from "vitest";

import {
  isSkillPreviewFile,
  skillCategoryLabel,
  skillLocation,
} from "./skills-paths";

describe("isSkillPreviewFile", () => {
  it("is true only for what is in the preview folder of a skill", () => {
    expect(
      isSkillPreviewFile(
        "contributors/alice/skills/devops/deploy/preview/preview.json",
      ),
    ).toBe(true);
    expect(
      isSkillPreviewFile(
        "contributors/alice/skills/devops/deploy/preview/clips/one.json",
      ),
    ).toBe(true);

    for (const path of [
      "contributors/alice/skills/devops/deploy/SKILL.md",
      "contributors/alice/skills/devops/deploy/references/preview.md",
      "contributors/alice/skills/devops/deploy/previews/a.json",
      "contributors/alice/skills/rules/AGENTS.md",
      "contributors/alice/tools/deploy/preview/preview.json",
    ]) {
      expect(isSkillPreviewFile(path), path).toBe(false);
    }
  });
});

describe("skillLocation", () => {
  it("reads the owner, the category and the skill from the path of a file", () => {
    expect(
      skillLocation("contributors/alice/skills/devops/deploy/SKILL.md"),
    ).toEqual({
      owner: "alice",
      category: "devops",
      skill: "deploy",
      file: "SKILL.md",
    });
    expect(
      skillLocation(
        "contributors/alice/skills/video/scroll-world/references/pipeline.md",
      ),
    ).toMatchObject({ skill: "scroll-world", file: "references/pipeline.md" });
  });

  it("gives no skill to what sits beside the categories or is not a skill file", () => {
    for (const path of [
      "contributors/synasapmob/skills/rules/AGENTS.md",
      "contributors/synasapmob/skills/frontend",
      "contributors/synasapmob/tools/memory/memory.py",
      "contributors/synasapmob/extensions/jobs/jobs.md",
      "contributors/synasapmob/skills/video/scroll-world/__pycache__/x.pyc",
      "contributors/synasapmob/skills/video/.git/config",
    ]) {
      expect(skillLocation(path), path).toBeNull();
    }
  });
});

describe("skillCategoryLabel", () => {
  it("names a category by its folder", () => {
    expect(skillCategoryLabel("frontend")).toBe("Frontend");
    expect(skillCategoryLabel("front-end")).toBe("Front end");
    expect(skillCategoryLabel("back_end")).toBe("Back end");
    expect(skillCategoryLabel("devops")).toBe("Devops");
  });
});
