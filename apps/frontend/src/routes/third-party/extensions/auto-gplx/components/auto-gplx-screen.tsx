import { tv } from "tailwind-variants";

import type { Scene } from "../utils/auto-gplx-scene";
import {
  ACTION_ROLES,
  formatElapsed,
  OPTIONS,
  type OptionNumber,
  type SimTab,
} from "../utils/auto-gplx-timeline";

/** The answers of the question on the screen: Pointer reads the question and clicks its answer from the bank. */
const ANSWERS: Record<OptionNumber, string> = {
  1: "1- Red",
  2: "2- Green",
  3: "3- Blue",
  4: "4- Yellow",
};

/** What the app clicks on the screen: it takes a ring in the blue of the app while a click lands on it. */
const target = tv({
  base: "border-2 shadow-[0_4px_12px_rgba(30,41,59,0.12)] transition-[box-shadow,border-color] duration-150",
  variants: {
    landed: {
      true: "border-[#007bff]! shadow-[0_0_0_5px_rgba(0,123,255,0.22),0_4px_12px_rgba(30,41,59,0.12)]!",
    },
  },
});

const actionTarget = tv({
  extend: target,
  base: "absolute grid h-11.5 w-27 -translate-y-1/2 place-items-center rounded-[10px] bg-white text-center text-[13px] font-bold text-slate-700",
  variants: {
    role: {
      Done: "right-2.5 border-green-300",
      Practice: "left-2.5 border-indigo-300",
    },
  },
});

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg bg-slate-900/90 px-2.25 py-1 text-[11px] leading-tight text-slate-200">
      {label}
      <b className="block font-mono text-[15px] text-white">{value}</b>
    </div>
  );
}

function statsOf(scene: Scene, tab: SimTab) {
  if (tab === "click") {
    return [
      ["Clicks", scene.stats.n],
      ["Elapsed", formatElapsed(scene.elapsed)],
    ] as const;
  }

  return [
    ["Clicks", scene.stats.n],
    ["Arrows", scene.stats.r],
    ["Actions", scene.stats.a],
  ] as const;
}

/** The three shortcuts that click: where they click on the screen, and how often they did. */
function ActionTargets({ scene }: { scene: Scene }) {
  return ACTION_ROLES.map((role) => (
    <div
      key={role}
      data-sim={`act-${role}`}
      style={{ top: "84%" }}
      className={actionTarget({
        landed: scene.hit.includes(`act-${role}`),
        role,
      })}
    >
      <div>
        {role}
        <small className="block text-[11px] font-semibold text-[#8b93a1]">
          clicked{" "}
          <b className="font-bold text-slate-900">
            {scene.counts[`act-${role}`] ?? 0}
          </b>
          ×
        </small>
      </div>
    </div>
  ));
}

/** The question on the screen, with its answers wherever it puts them: each says how many times it was clicked. */
function Answers({ scene }: { scene: Scene }) {
  return (
    <div className="absolute inset-x-8 top-[18%] bottom-[26%] flex flex-col justify-center gap-2">
      <p className="font-semibold text-slate-700">Which colour is the sky?</p>

      {OPTIONS.map((option) => (
        <div
          key={option}
          data-sim={`ans-${option}`}
          className={target({
            landed: scene.hit.includes(`ans-${option}`),
            className:
              "flex items-center justify-between rounded-lg border-slate-300 bg-white px-3 py-1.5 text-[13px] font-semibold text-slate-700",
          })}
        >
          {ANSWERS[option]}

          <small className="text-[11px] font-semibold text-[#8b93a1]">
            clicked{" "}
            <b className="font-bold text-slate-900">
              {scene.counts[`ans-${option}`] ?? 0}
            </b>
            ×
          </small>
        </div>
      ))}
    </div>
  );
}

interface AutoGplxScreenProps {
  scene: Scene;
  tab: SimTab;
}

/** The screen the app works on: the targets it clicks and presses on, and what it counted. */
export default function AutoGplxScreen({ scene, tab }: AutoGplxScreenProps) {
  return (
    <div
      data-sim="screen"
      className="relative min-h-95 min-w-0 overflow-hidden rounded-xl border border-[#b9c6e4] bg-linear-to-br from-[#cfe0ff] to-[#e4defa] lg:min-h-0"
    >
      <div className="absolute inset-x-2.5 top-[14%] bottom-[22%] rounded-xl border border-[#c8d3ee] bg-white/80" />

      {tab === "click" ? (
        <div
          data-sim="zone"
          style={{ top: "46%" }}
          className={target({
            landed: scene.hit.includes("zone"),
            className:
              "absolute left-1/2 grid h-14 w-37.5 place-items-center rounded-xl border-[#0062cc] bg-[#007bff] text-center text-[15px] font-bold text-white -translate-1/2",
          })}
        >
          <div>
            Next ▸
            <small className="block text-[11px] font-semibold text-[#cfe3ff]">
              {scene.counts.zone ?? 0} clicks so far
            </small>
          </div>
        </div>
      ) : null}

      {tab === "pointer" ? <Answers scene={scene} /> : null}

      {tab === "click" ? null : <ActionTargets scene={scene} />}

      <div className="absolute top-2.5 left-2.5 z-10 flex flex-wrap gap-1.5">
        {statsOf(scene, tab).map(([label, value]) => (
          <Stat key={label} label={label} value={value} />
        ))}
      </div>

      {scene.wait ? (
        <div className="absolute top-2.5 right-2.5 z-10 min-w-47.5 rounded-[10px] border border-[#c8d3ee] bg-white/90 px-2.5 py-1.5 text-[11.5px] text-slate-700">
          {scene.wait.label} in {scene.wait.remaining.toFixed(1)} s
          <div className="mt-1.25 h-1.25 overflow-hidden rounded-full bg-[#dbe4f5]">
            <div
              className="h-full bg-[#007bff]"
              style={{ width: `${scene.wait.progress * 100}%` }}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
