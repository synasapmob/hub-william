import { useEffect, useMemo, useRef, useState } from "react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { sceneAt } from "./auto-gplx-scene";
import AutoGplxSceneView from "./auto-gplx-scene-view";
import { buildTimeline, SIM_TABS, type SimTab } from "./auto-gplx-timeline";

/** The tour stays on its last scene this long, then begins again. */
const HOLD_SECONDS = 1.5;
/** The scene is drawn at most this many times a second: the mouse glides by itself between. */
const FRAME_SECONDS = 1 / 30;

const TAB_NAMES: Record<SimTab, string> = {
  click: "Click",
  keyboard: "Keyboard",
  pointer: "Pointer",
};

function prefersReducedMotion() {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/**
 * The tour of one tab: it plays for ever, and begins again when it ends. A
 * person who prefers less motion sees its first scene, still.
 */
function AutoGplxPlayer({ tab }: { tab: SimTab }) {
  const timeline = useMemo(() => buildTimeline(tab), [tab]);
  const { duration } = timeline;

  const [time, setTime] = useState(0);
  const [animated] = useState(() => !prefersReducedMotion());
  // Nothing glides to where it is on the first scene, or when the tour begins again.
  const [instant, setInstant] = useState(true);
  const [, setResized] = useState(0);
  // Where the tour is, in seconds: the state is what was drawn last.
  const clock = useRef(0);

  const scene = useMemo(
    () => sceneAt(timeline, Math.min(time, duration)),
    [timeline, time, duration],
  );

  useEffect(() => {
    if (!animated) return;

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
  }, [animated, duration]);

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

  return <AutoGplxSceneView instant={instant} scene={scene} tab={tab} />;
}

/**
 * A simulated tour of each tab of the app, in a player that has nothing but its
 * tabs: the window of the app, the screen it works on and a keyboard, with a
 * mouse that does what a person does. It is a simulation of what the app does
 * (see auto-gplx-timeline.ts), not a recording.
 */
export default function AutoGplxSimulator() {
  const [tab, setTab] = useState<SimTab>("click");

  return (
    <Tabs
      value={tab}
      onValueChange={(value) => setTab(value as SimTab)}
      className="gap-0 overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 text-slate-200 shadow-2xl"
    >
      <div className="flex flex-wrap items-center gap-3 border-b border-white/10 px-4 py-3">
        <TabsList
          aria-label="Tabs of the app"
          className="h-auto gap-2 bg-transparent p-0"
        >
          {SIM_TABS.map((name) => (
            <TabsTrigger
              key={name}
              value={name}
              className="h-auto flex-none rounded-full border-slate-700 bg-slate-900 px-3.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800 hover:text-white data-[state=active]:border-blue-500 data-[state=active]:bg-blue-600 data-[state=active]:text-white data-[state=active]:shadow-none"
            >
              {TAB_NAMES[name]}
            </TabsTrigger>
          ))}
        </TabsList>

        <span className="ml-auto rounded-full border border-slate-700 px-2.25 py-px text-[11px] text-slate-400">
          Simulation · loops
        </span>
      </div>

      <TabsContent value={tab}>
        <AutoGplxPlayer key={tab} tab={tab} />
      </TabsContent>
    </Tabs>
  );
}
