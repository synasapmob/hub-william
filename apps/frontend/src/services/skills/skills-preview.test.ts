import { describe, expect, it } from "vitest";

import { parseSkillPreview } from "./skills-preview";

const PATH = "contributors/alice/skills/devops/deploy/preview/preview.json";

describe("parseSkillPreview", () => {
  it("reads the label a page calls the skill by, and refuses an empty one", () => {
    expect(
      parseSkillPreview('{"label":"motion-kit"}', PATH),
    ).toEqual({ label: "motion-kit" });
    expect(() => parseSkillPreview('{"label":""}', PATH)).toThrow(PATH);
  });

  it("reads a video, a session, or both", () => {
    expect(
      parseSkillPreview('{"video":"https://example.com/demo.mp4"}', PATH),
    ).toEqual({ video: "https://example.com/demo.mp4" });

    expect(
      parseSkillPreview(
        JSON.stringify({
          session: [
            { kind: "prompt", text: "Ship it" },
            { kind: "skill", name: "deploy" },
            { kind: "message", text: "Deploying." },
            {
              kind: "tool",
              name: "Write",
              target: "a.ts",
              result: "Wrote 3 lines",
              code: ["const a = 1;", "", "export default a;"],
              more: "… +1 line",
            },
          ],
        }),
        PATH,
      ).session,
    ).toHaveLength(4);

    expect(
      parseSkillPreview(
        '{"video":"https://example.com/demo.mp4","session":[{"kind":"prompt","text":"Hi"}]}',
        PATH,
      ),
    ).toMatchObject({
      video: expect.any(String),
      session: [expect.anything()],
    });
  });

  it("keeps a blank line of code", () => {
    const preview = parseSkillPreview(
      '{"session":[{"kind":"tool","name":"Edit","target":"a.ts","result":"Updated","code":["a","","b"]}]}',
      PATH,
    );

    expect(preview.session?.[0]).toMatchObject({ code: ["a", "", "b"] });
  });

  it("names the file when it is not JSON", () => {
    expect(() => parseSkillPreview("{ nope", PATH)).toThrow(
      new RegExp(`^${PATH} is not JSON`),
    );
  });

  it("names the file and the field when a step is wrong", () => {
    expect(() =>
      parseSkillPreview('{"session":[{"kind":"prompt"}]}', PATH),
    ).toThrow(/preview\.json is not a skill preview[\s\S]*session/);
    expect(() =>
      parseSkillPreview('{"session":[{"kind":"shout","text":"hi"}]}', PATH),
    ).toThrow(/not a skill preview/);
    expect(() => parseSkillPreview('{"session":[]}', PATH)).toThrow(
      /not a skill preview/,
    );
  });

  it("accepts only a video that is hosted over https, and nothing it does not know", () => {
    for (const source of [
      '{"video":"http://example.com/demo.mp4"}',
      '{"video":"demo.mp4"}',
      '{"video":"javascript:alert(1)"}',
      '{"poster":"a.webp"}',
    ]) {
      expect(() => parseSkillPreview(source, PATH), source).toThrow(
        /not a skill preview/,
      );
    }
  });

  it("reads the clips of a library of references, and only over https", () => {
    const library = { clips: "https://alice.github.io/motion-kit/media" };

    expect(
      parseSkillPreview(JSON.stringify({ library }), PATH).library,
    ).toEqual(library);

    for (const wrong of [
      { clips: "http://alice.github.io/media" },
      { clips: "media" },
      {},
      { ...library, repository: "alice/motion-kit" },
    ]) {
      expect(() =>
        parseSkillPreview(JSON.stringify({ library: wrong }), PATH),
      ).toThrow(/not a skill preview/);
    }
  });
});
