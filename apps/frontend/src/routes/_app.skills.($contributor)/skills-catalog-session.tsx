import { useEffect, useRef, useState } from "react";
import { tv } from "tailwind-variants";

import type { SessionStep } from "@/services/skills/skills-preview";

const START_MS = 400;
const TICK_MS = 40;
const CHAR_MS = 22;
const LINE_MS = 120;
const RESULT_DELAY_MS = 350;
const STEP_GAP_MS = 650;
/** How long the finished session stays on screen before it starts again. */
const HOLD_MS = 2500;

// The box has a fixed ratio, like the video it stands in for, and it is a
// picture of a session, not a terminal: what does not fit is scrolled away by
// the script as the session goes, and the reader cannot scroll it, select it or
// see a scrollbar.
const terminal = tv({
  slots: {
    root: "flex flex-col overflow-hidden bg-zinc-950",
    header:
      "flex shrink-0 items-center justify-between border-b border-zinc-800 font-mono text-zinc-400",
    body: "pointer-events-none min-h-0 flex-1 overflow-hidden font-mono text-zinc-200 select-none",
    prompt: "border border-zinc-700",
  },
  variants: {
    variant: {
      // In the sheet: the size of a video player.
      sheet: {
        root: "aspect-video rounded-xl border border-zinc-800 shadow-xs",
        header: "px-4 py-2 text-[11px]",
        body: "space-y-3 p-4 text-xs/relaxed",
        prompt: "rounded-md px-3 py-2",
      },
      // On a card: it fills the picture.
      card: {
        root: "size-full",
        header: "px-3 py-1.5 text-[10px]",
        body: "space-y-2 p-3 text-[10px]/relaxed",
        prompt: "rounded px-2 py-1",
      },
    },
  },
});

const line = tv({
  variants: { shown: { true: "", false: "hidden" } },
});

/** The lines of a file with their numbers, which are also what tells them apart: a blank line is the same text as another blank line. */
function numbered(code: readonly string[] = []) {
  return code.map((text, index) => ({ number: index + 1, text }));
}

function duration(step: SessionStep) {
  switch (step.kind) {
    case "prompt":
      return step.text.length * CHAR_MS;
    case "skill":
      return RESULT_DELAY_MS;
    case "tool":
      return RESULT_DELAY_MS + (step.code?.length ?? 0) * LINE_MS;
    case "message":
      return 0;
  }
}

function schedule(steps: readonly SessionStep[]) {
  let at = START_MS;
  const timed = steps.map((step) => {
    const start = at;

    at += duration(step) + STEP_GAP_MS;

    return { step, start };
  });

  return { timed, total: at };
}

/** The session as plain text, for a screen reader: the picture of it is hidden from one. */
function transcript(steps: readonly SessionStep[]) {
  return steps
    .map((step) => {
      switch (step.kind) {
        case "prompt":
          return `You: ${step.text}`;
        case "skill":
          return `Claude loads the skill ${step.name}.`;
        case "message":
          return `Claude: ${step.text}`;
        case "tool":
          return `Claude runs ${step.name} on ${step.target}: ${step.result}`;
      }
    })
    .join(" ");
}

type Variant = "sheet" | "card";

interface StepViewProps {
  step: SessionStep;
  /** Milliseconds since this step began; negative before it does. */
  t: number;
  variant: Variant;
}

function StepView({ step, t, variant }: StepViewProps) {
  switch (step.kind) {
    case "prompt": {
      const typed = Math.min(
        Math.max(Math.floor(t / CHAR_MS), 0),
        step.text.length,
      );

      return (
        <div className={terminal({ variant }).prompt()}>
          <span className="text-zinc-500">&gt; </span>

          <span>{step.text.slice(0, typed)}</span>

          {t >= 0 && typed < step.text.length ? (
            <span className="text-zinc-300">▌</span>
          ) : null}
        </div>
      );
    }

    case "skill":
      return (
        <div className={line({ shown: t >= 0 })}>
          <p>
            <span className="text-emerald-400">●</span> Skill(
            <span className="text-zinc-50">{step.name}</span>)
          </p>

          <p className={line({ shown: t >= RESULT_DELAY_MS })}>
            <span className="text-zinc-500">{"  ⎿  "}</span>
            <span className="text-zinc-400">Successfully loaded skill</span>
          </p>
        </div>
      );

    case "message":
      return (
        <div className={line({ shown: t >= 0 })}>
          <p>
            <span className="text-zinc-100">●</span> {step.text}
          </p>
        </div>
      );

    case "tool":
      return (
        <div className={line({ shown: t >= 0 })}>
          <p>
            <span className="text-emerald-400">●</span> {step.name}(
            <span className="text-zinc-50">{step.target}</span>)
          </p>

          <div className={line({ shown: t >= RESULT_DELAY_MS })}>
            <p>
              <span className="text-zinc-500">{"  ⎿  "}</span>
              <span className="text-zinc-400">{step.result}</span>
            </p>

            <ol className="mt-1 pl-6 text-zinc-300">
              {numbered(step.code).map(({ number, text }) => (
                <li
                  key={number}
                  className={line({
                    shown: t >= RESULT_DELAY_MS + number * LINE_MS,
                  })}
                >
                  <span className="mr-3 inline-block w-5 text-right text-zinc-600">
                    {number}
                  </span>

                  <span className="whitespace-pre">{text}</span>
                </li>
              ))}

              {step.more ? (
                <li className="text-zinc-500">
                  <span className="mr-3 inline-block w-5" />

                  {step.more}
                </li>
              ) : null}
            </ol>
          </div>
        </div>
      );
  }
}

function prefersReducedMotion() {
  return (
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

interface SkillsCatalogSessionProps {
  steps: readonly SessionStep[];
  variant?: Variant;
  /**
   * Whether it plays, again and again, from the start when it appears. A card
   * that is not hovered shows the finished session as a still; give it a new
   * `key` to start it.
   */
  autoplay?: boolean;
}

/**
 * An example session in the look of Claude Code: the prompt is typed, the skill
 * is loaded, and Claude does the work the way the skill says to. It is a
 * script replayed, not a run: it executes nothing. It loops until it goes away,
 * and with reduced motion the whole session is there at once.
 */
export default function SkillsCatalogSession({
  steps,
  variant = "sheet",
  autoplay = true,
}: SkillsCatalogSessionProps) {
  const { timed, total } = schedule(steps);
  const { root, header, body } = terminal({ variant });

  const bodyRef = useRef<HTMLDivElement>(null);
  const animated = autoplay && !prefersReducedMotion();
  const [elapsed, setElapsed] = useState(() =>
    animated ? 0 : Number.POSITIVE_INFINITY,
  );

  // While it plays it never stops: after the last frame is held for a moment,
  // it starts again, so there is nothing for the reader to restart.
  useEffect(() => {
    if (!animated) return;

    const id = window.setInterval(
      () =>
        setElapsed((value) =>
          value + TICK_MS >= total + HOLD_MS ? 0 : value + TICK_MS,
        ),
      TICK_MS,
    );

    return () => window.clearInterval(id);
  }, [animated, total]);

  // Follow the newest line, as a terminal does. A session shown as a still
  // stays at the top. The reader cannot scroll it: it only shows what happens.
  useEffect(() => {
    const element = bodyRef.current;

    if (element && Number.isFinite(elapsed)) {
      element.scrollTop = element.scrollHeight;
    }
  }, [elapsed]);

  return (
    <div aria-hidden={variant === "card" ? true : undefined} className={root()}>
      <div className={header()}>
        <span>Claude Code</span>
      </div>

      <div ref={bodyRef} aria-hidden="true" className={body()}>
        {timed.map(({ step, start }) => (
          <StepView
            key={`${step.kind}-${start}`}
            step={step}
            t={elapsed - start}
            variant={variant}
          />
        ))}
      </div>

      {variant === "sheet" ? (
        <p className="sr-only">{transcript(steps)}</p>
      ) : null}
    </div>
  );
}
