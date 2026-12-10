import { cn } from "@/utils/utils.class-names";

import type { Scene } from "./auto-gplx-scene";
import { Reveal } from "./auto-gplx-window";
import {
  ACTION_ROLES,
  formatElapsed,
  keyId,
  PAD_IDS,
  type PadId,
  type SimTab,
} from "./auto-gplx-timeline";

/** Where each position of the Pointer tab is on the screen: a row on the middle line of the white card. */
const PAD_LEFT: Record<PadId, string> = { A: "25%", B: "50%", C: "75%" };

const ACTION_BORDER = {
  Done: "border-green-300",
  Practice: "border-indigo-300",
  Retry: "border-orange-300",
} as const;

const ACTION_PLACE = {
  Done: "right-2.5 -translate-y-1/2",
  Practice: "left-2.5 -translate-y-1/2",
  Retry: "left-1/2 -translate-1/2",
} as const;

const LANDED =
  "border-[#007bff]! shadow-[0_0_0_5px_rgba(0,123,255,0.22),0_4px_12px_rgba(30,41,59,0.12)]!";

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
    [tab === "keyboard" ? "Key presses" : "Clicks", scene.stats.n],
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
      className={cn(
        "absolute grid h-11.5 w-27 place-items-center rounded-[10px] border-2 bg-white text-center text-[13px] font-bold text-slate-700 shadow-[0_4px_12px_rgba(30,41,59,0.12)] transition-[box-shadow,border-color] duration-150",
        ACTION_BORDER[role],
        ACTION_PLACE[role],
        scene.hit.includes(`act-${role}`) && LANDED,
      )}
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

/** The shortcut of each step, with the number of times its key was pressed. */
function ShortcutBadges({ scene }: { scene: Scene }) {
  return (
    <div className="absolute inset-x-2.5 top-[14%] bottom-[22%] grid place-content-center">
      <div aria-hidden="true">
        {[0, 1, 2].map((row) => {
          const label = scene.fields[`key-${row}`];
          const lit = scene.lit.includes(keyId(label));
          const count = scene.counts[`row-${row}`] ?? 0;

          return (
            <Reveal key={row} shown={row < scene.rows}>
              <div className="flex w-36 items-center justify-between py-1.5">
                <span
                  key={`key-${label}`}
                  className={cn(
                    "animate-in grid h-8 min-w-12 place-items-center rounded-lg border border-b-[3px] border-slate-300 bg-linear-to-b from-white to-slate-100 px-3 font-mono text-sm font-bold text-slate-700 transition-colors duration-100 fade-in",
                    lit &&
                      "translate-y-px border-b border-[#0062cc] bg-[#007bff] bg-none text-white",
                  )}
                >
                  {label}
                </span>

                <span
                  key={`count-${count}`}
                  className="animate-in font-mono text-2xl font-bold text-slate-900 tabular-nums duration-200 zoom-in-75"
                >
                  {count}
                </span>
              </div>
            </Reveal>
          );
        })}
      </div>
    </div>
  );
}

function Log({ scene }: { scene: Scene }) {
  return (
    <div className="flex min-h-7 flex-wrap gap-2">
      {scene.log.map((line, index) => (
        <div
          key={`${index}-${line.text}`}
          className={cn(
            "rounded-md border border-l-[3px] border-slate-200 border-l-[#007bff] bg-white px-2 py-1 font-mono text-[11px] whitespace-pre text-slate-800",
            line.tone === "act" && "border-l-[#ea6a00]",
            line.tone === "done" && "border-l-green-600",
          )}
        >
          {line.text}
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
    <div className="grid min-w-0 grid-rows-[minmax(0,1fr)_auto] gap-2">
      <div
        data-sim="screen"
        className="relative min-h-95 overflow-hidden rounded-xl border border-[#b9c6e4] bg-linear-to-br from-[#cfe0ff] to-[#e4defa] lg:min-h-0"
      >
        <div className="absolute inset-x-2.5 top-[14%] bottom-[22%] rounded-xl border border-[#c8d3ee] bg-white/80" />

        {tab === "click" ? (
          <div
            data-sim="zone"
            style={{ top: "46%" }}
            className={cn(
              "absolute left-1/2 grid h-14 w-37.5 place-items-center rounded-xl border-2 border-[#0062cc] bg-[#007bff] text-center text-[15px] font-bold text-white shadow-[0_4px_12px_rgba(30,41,59,0.12)] transition-[box-shadow,border-color] duration-150 -translate-1/2",
              scene.hit.includes("zone") && LANDED,
            )}
          >
            <div>
              Next ▸
              <small className="block text-[11px] font-semibold text-[#cfe3ff]">
                {scene.counts.zone ?? 0} clicks so far
              </small>
            </div>
          </div>
        ) : null}

        {tab === "keyboard" ? <ShortcutBadges scene={scene} /> : null}

        {tab === "pointer"
          ? PAD_IDS.map((pad, index) => (
              <div
                key={pad}
                data-sim={`pad-${pad}`}
                style={{ left: PAD_LEFT[pad], top: "46%" }}
                className={cn(
                  "absolute grid h-17.5 w-24 place-items-center rounded-xl border-2 border-slate-400 bg-white text-center font-bold text-slate-700 shadow-[0_4px_12px_rgba(30,41,59,0.12)] transition-[box-shadow,border-color,opacity,scale] duration-500 -translate-1/2 motion-reduce:transition-none",
                  // A step that + Add made fades in with its position.
                  index < scene.rows
                    ? "scale-100 opacity-100"
                    : "scale-90 opacity-0",
                  scene.hit.includes(`pad-${pad}`) && LANDED,
                )}
              >
                <div>
                  <small className="block text-[11px] font-semibold text-[#8b93a1]">
                    Position {pad}
                  </small>
                  <b className="block text-xl leading-none text-slate-900">
                    {scene.counts[`pad-${pad}`] ?? 0}
                  </b>
                </div>
              </div>
            ))
          : null}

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

        <div className="absolute bottom-2 left-3 text-[11px] tracking-wider text-[#56628a] uppercase">
          Simulated screen
        </div>
      </div>

      <Log scene={scene} />
    </div>
  );
}
