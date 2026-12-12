import { z } from "zod";

/**
 * One step of an example session, in the look of Claude Code: the prompt, the
 * skill being loaded, a message, or a tool call with what it printed and,
 * when it wrote a file, the lines of it.
 */
const sessionStepSchema = z.discriminatedUnion("kind", [
  z.strictObject({ kind: z.literal("prompt"), text: z.string().min(1) }),
  z.strictObject({ kind: z.literal("skill"), name: z.string().min(1) }),
  z.strictObject({ kind: z.literal("message"), text: z.string().min(1) }),
  z.strictObject({
    kind: z.literal("tool"),
    name: z.string().min(1),
    target: z.string().min(1),
    result: z.string().min(1),
    /** The lines of the file, shown with their numbers; a blank line is "". */
    code: z.array(z.string()).optional(),
    /** What is left out after the code, such as `… +17 lines`. */
    more: z.string().min(1).optional(),
  }),
]);

/**
 * What a skill shows beside its text, from `preview/preview.json` in its
 * folder: a video, an example session, or both. A skill with neither is a
 * text card.
 */
const skillPreviewSchema = z.strictObject({
  /** Where the video is hosted: not in this repository, which keeps no binary. */
  video: z.url({ protocol: /^https$/ }).optional(),
  session: z.array(sessionStepSchema).min(1).optional(),
});

export type SessionStep = z.infer<typeof sessionStepSchema>;

export type SkillPreview = z.infer<typeof skillPreviewSchema>;

/** Read a `preview.json`, or throw an error that names the file and what is wrong with it. */
export function parseSkillPreview(source: string, path: string): SkillPreview {
  let json: unknown;

  try {
    json = JSON.parse(source);
  } catch (cause) {
    throw new Error(`${path} is not JSON: ${String(cause)}`, { cause });
  }

  const result = skillPreviewSchema.safeParse(json);

  if (!result.success) {
    throw new Error(
      `${path} is not a skill preview:\n${z.prettifyError(result.error)}`,
    );
  }

  return result.data;
}
