import { Pause, Play, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { cn } from "@/utils/utils.class-names";

import { sceneAt } from "./auto-gplx-scene";
import AutoGplxSceneView from "./auto-gplx-scene-view";
import { buildTimeline, type SimOs, type SimTab } from "./auto-gplx-timeline";

/** The tour stays on its last scene this long, then begins again. */
const HOLD_SECONDS = 1.5;
/** The scene is drawn at most this many times a second: the mouse glides by itself between. */
const FRAME_SECONDS = 1 / 30;
/** The bar has this many steps. */
const SEEK_STEPS = 1000;

const OS_NAMES: Record<SimOs, string> = { mac: "macOS", win: "Windows" };

function minutes(seconds: number) {
  const whole = Math.max(0, Math.round(seconds));

  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

function prefersReducedMotion() {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

interface AutoGplxSimulatorProps {
  tab: SimTab;
  os: SimOs;
  onOsChange: (os: SimOs) => void;
}

/**
 * The tour of one tab of the app, as a player: it plays on a loop, and it can be
 * paused, begun again, dragged to any second or sent to a chapter. It is a
 * simulation of what the app does (see auto-gplx-timeline.ts), not a recording.
 *
 * A person who prefers less motion finds it paused.
 */
export default function AutoGplxSimulator({
  onOsChange,
  os,
  tab,
}: AutoGplxSimulatorProps) {
  const timeline = useMemo(() => buildTimeline(tab, os), [tab, os]);
  const { chapters, duration } = timeline;

  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(() => !prefersReducedMotion());
  const [scrubbing, setScrubbing] = useState(false);
  // Nothing glides to where it is on the first scene, or when the tour jumps.
  const [instant, setInstant] = useState(true);
  const [, setResized] = useState(0);
  // Where the tour is, in seconds: the state is what was drawn last.
  const clock = useRef(0);

  const scene = useMemo(
    () => sceneAt(timeline, Math.min(time, duration)),
    [timeline, time, duration],
  );

  function seek(seconds: number) {
    clock.current = seconds;
    setTime(seconds);
    setInstant(true);
  }

  useEffect(() => {
    if (!playing || scrubbing) return;

    let frame = 0;
    let last = performance.now();
    let drawn = last;

    const tick = (now: number) => {
      const passed = Math.min(0.1, (now - last) / 1000);

      last = now;

      let next = clock.current + passed;

      if (next >= duration + HOLD_SECONDS) {
        next = 0;
        setInstant(true);
        drawn = 0;
      }

      clock.current = next;

      if (now - drawn >= FRAME_SECONDS * 1000) {
        drawn = now;
        setTime(next);
      }

      frame = requestAnimationFrame(tick);
    };

    frame = requestAnimationFrame(tick);

    return () => cancelAnimationFrame(frame);
  }, [playing, scrubbing, duration]);

  // Glide again two frames after a jump.
  useEffect(() => {
    if (!instant) return;

    let second = 0;
    const first = requestAnimationFrame(() => {
      second = requestAnimationFrame(() => setInstant(false));
    });

    return () => {
      cancelAnimationFrame(first);
      cancelAnimationFrame(second);
    };
  }, [instant]);

  // The mouse and the rest are put by the size of the scene: draw it again when that changes.
  useEffect(() => {
    const redraw = () => setResized((count) => count + 1);

    window.addEventListener("resize", redraw);

    return () => window.removeEventListener("resize", redraw);
  }, []);

  const shown = Math.min(time, duration);

  return (
    <div className="flex min-w-0 flex-1 flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 text-slate-200 shadow-2xl">
      <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-2.5 text-xs text-slate-400">
        <span className="size-2 animate-pulse rounded-full bg-red-500 shadow-[0_0_0_3px_rgba(239,68,68,0.2)] motion-reduce:animate-none" />
        <span className="capitalize">{tab} tab</span>
        <span className="ml-auto rounded-full border border-slate-700 px-2.25 py-px text-[11px]">
          Simulation · loops
        </span>
      </div>

      <AutoGplxSceneView
        instant={instant}
        modifier={timeline.modifier}
        os={os}
        scene={scene}
        tab={tab}
      />

      <div className="min-h-19 bg-[#0b1220] px-5 pt-3.5 pb-1.5">
        <p className="text-base font-semibold text-white">
          {chapters[Math.max(0, scene.stage)]?.title}
        </p>
        <p className="text-sm text-slate-400">
          {chapters[Math.max(0, scene.stage)]?.caption}
        </p>
      </div>

      <ol className="flex flex-wrap gap-1.5 bg-[#0b1220] px-4 py-1">
        {chapters.map((chapter, index) => (
          <li key={chapter.title}>
            <button
              type="button"
              aria-current={index === scene.stage ? "step" : undefined}
              onClick={() => {
                seek(chapter.t + 0.01);
                setPlaying(true);
              }}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border border-[#243047] bg-[#111a2d] px-2.75 py-0.75 text-[11.5px] text-[#8fa0bb] transition-colors hover:text-white focus-visible:ring-2 focus-visible:ring-blue-400 focus-visible:outline-hidden",
                index < scene.stage && "border-[#14532d] text-green-300",
                index === scene.stage &&
                  "border-blue-500 bg-blue-700 text-white",
              )}
            >
              <span className="font-bold opacity-70">{index + 1}</span>
              {chapter.title}
            </button>
          </li>
        ))}
      </ol>

      <div className="flex flex-wrap items-center gap-2.5 bg-[#0b1220] px-4 pt-2 pb-3.5 text-xs text-slate-300">
        <button
          type="button"
          aria-label={playing ? "Pause the tour" : "Play the tour"}
          onClick={() => {
            if (!playing && clock.current >= duration) seek(0);

            setPlaying(!playing);
          }}
          className="grid h-7.5 min-w-8 place-items-center rounded-lg border border-slate-700 bg-slate-800 px-2.5 text-slate-100 hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-blue-400 focus-visible:outline-hidden"
        >
          {playing ? (
            <Pause aria-hidden="true" className="size-3.5" />
          ) : (
            <Play aria-hidden="true" className="size-3.5" />
          )}
        </button>

        <button
          type="button"
          aria-label="Begin the tour again"
          onClick={() => {
            seek(0);
            setPlaying(true);
          }}
          className="grid h-7.5 min-w-8 place-items-center rounded-lg border border-slate-700 bg-slate-800 px-2.5 text-slate-100 hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-blue-400 focus-visible:outline-hidden"
        >
          <RotateCcw aria-hidden="true" className="size-3.5" />
        </button>

        <div className="flex min-w-40 flex-[1_1_220px] items-center gap-2.5">
          <input
            type="range"
            aria-label="Position in the tour"
            aria-valuetext={`${minutes(shown)} of ${minutes(duration)}`}
            className="h-1.25 flex-1 accent-blue-400"
            max={SEEK_STEPS}
            min={0}
            value={Math.round((shown / duration) * SEEK_STEPS)}
            onBlur={() => setScrubbing(false)}
            onChange={(event) =>
              seek((Number(event.target.value) / SEEK_STEPS) * duration)
            }
            onPointerDown={() => setScrubbing(true)}
            onPointerUp={() => setScrubbing(false)}
          />
          <span className="min-w-23 font-mono text-slate-400">
            {minutes(shown)} / {minutes(duration)}
          </span>
        </div>

        <div role="group" aria-label="System" className="inline-flex gap-0.5">
          {(Object.keys(OS_NAMES) as SimOs[]).map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={os === name}
              onClick={() => onOsChange(name)}
              className={cn(
                "h-7.5 rounded-lg border border-slate-700 bg-slate-800 px-2.5 text-slate-100 hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-blue-400 focus-visible:outline-hidden",
                os === name && "border-blue-600 bg-blue-600 hover:bg-blue-600",
              )}
            >
              {OS_NAMES[name]}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
