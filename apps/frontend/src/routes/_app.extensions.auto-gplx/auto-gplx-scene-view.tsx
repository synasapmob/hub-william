import { useLayoutEffect, useRef } from "react";

import { cn } from "@/utils/utils.class-names";

import AutoGplxKeyboard from "./auto-gplx-keyboard";
import type { Scene } from "./auto-gplx-scene";
import AutoGplxScreen from "./auto-gplx-screen";
import AutoGplxWindow from "./auto-gplx-window";
import type { SimOs, SimTab, StepAction } from "./auto-gplx-timeline";

const POPOVER_WIDTH = 262;
const DROPDOWN_OPTIONS: readonly StepAction[] = ["none", "Retry", "Practice"];

function MouseArrow() {
  return (
    <svg aria-hidden="true" height="26" viewBox="0 0 24 24" width="26">
      <path
        d="M4 2 4 19 8.6 14.9 11.6 21.5 14.2 20.3 11.2 13.8 17.4 13.6Z"
        fill="#fff"
        stroke="#111"
        strokeLinejoin="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

interface Point {
  x: number;
  y: number;
}

interface AutoGplxSceneViewProps {
  scene: Scene;
  tab: SimTab;
  os: SimOs;
  modifier: "Opt" | "Alt";
  /** The scene jumped (a bar was dragged, or the tour began again): nothing glides. */
  instant: boolean;
}

/**
 * The scene of the tour: the window of the app, the screen it works on and the
 * keyboard, with the mouse, the ripples of the clicks, the label of a picked
 * spot, the popover and the list of an Action over them.
 *
 * What is over the others (the mouse and the rest) is put where the element it
 * is for is, which only the browser knows once it has laid the scene out. So it
 * is put there after every render, straight on the node, and not through the
 * state: the mouse glides there by a transition of CSS.
 *
 * It is a picture, not a control: the written guide on the page says the same
 * in words.
 */
export default function AutoGplxSceneView({
  instant,
  modifier,
  os,
  scene,
  tab,
}: AutoGplxSceneViewProps) {
  const root = useRef<HTMLDivElement>(null);
  const cursor = useRef<HTMLDivElement>(null);
  const marker = useRef<HTMLDivElement>(null);
  const label = useRef<HTMLDivElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const dropdown = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const scenery = root.current;

    if (!scenery) return;

    const base = scenery.getBoundingClientRect();
    const find = (id: string) =>
      scenery.querySelector<HTMLElement>(`[data-sim="${id}"]`);

    /** The point of an element, as a fraction of it, in the scene. */
    const point = (id: string, fx = 0.5, fy = 0.5): Point | null => {
      const element = find(id);

      if (!element) return null;

      const box = element.getBoundingClientRect();

      return {
        x: box.left + box.width * fx - base.left,
        y: box.top + box.height * fy - base.top,
      };
    };

    const put = (node: HTMLElement | null, at: Point | null) => {
      if (!node || !at) return;

      node.style.left = `${at.x}px`;
      node.style.top = `${at.y}px`;
    };

    const mouse = point(scene.cursor.id, scene.cursor.fx, scene.cursor.fy);

    if (cursor.current && mouse) {
      cursor.current.style.transform = `translate(${mouse.x}px, ${mouse.y}px)`;
    }

    for (const ripple of Array.from(
      scenery.querySelectorAll<HTMLElement>("[data-ripple]"),
    )) {
      put(
        ripple,
        point(
          ripple.dataset.ripple ?? "",
          Number(ripple.dataset.fx),
          Number(ripple.dataset.fy),
        ),
      );
    }

    if (scene.marker) {
      const spot = point(scene.marker.el);
      const screen = find("screen")?.getBoundingClientRect();

      put(marker.current, spot);
      put(label.current, spot);

      // A spot low on the screen has its label above it, so that it stays inside.
      if (label.current && spot && screen) {
        label.current.dataset.low = String(
          spot.y + base.top - screen.top > screen.height * 0.7,
        );
      }
    }

    // A popover and a list open under the box they are for.
    const under = (
      node: HTMLElement | null,
      anchor: string,
      width: number,
      gap: number,
    ) => {
      const element = find(anchor);

      if (!node || !element) return;

      const box = element.getBoundingClientRect();

      node.style.left = `${Math.max(8, Math.min(box.left - base.left, base.width - width - 8))}px`;
      node.style.top = `${box.bottom - base.top + gap}px`;
    };

    if (scene.popover) {
      under(popover.current, scene.popover.anchor, POPOVER_WIDTH, 4);
    }

    if (scene.dropdown) {
      under(dropdown.current, scene.dropdown.anchor, 96, 2);

      if (dropdown.current) {
        dropdown.current.style.minWidth = `${Math.max(84, find(scene.dropdown.anchor)?.getBoundingClientRect().width ?? 0)}px`;
      }
    }
  });

  return (
    <div
      ref={root}
      aria-hidden="true"
      className={cn(
        "relative grid gap-x-4 gap-y-3 bg-[#e8edf5] p-4 lg:grid-cols-[310px_minmax(0,1fr)] lg:grid-rows-[430px_auto]",
        // The scene jumped: nothing glides to where it is.
        instant && "**:transition-none!",
      )}
    >
      <AutoGplxWindow modifier={modifier} os={os} scene={scene} tab={tab} />
      <AutoGplxScreen scene={scene} tab={tab} />
      <AutoGplxKeyboard lit={scene.lit} os={os} />

      {scene.ripples.map((ripple) => {
        const size = 12 + ripple.progress * 46;

        return (
          <span
            key={ripple.key}
            data-ripple={ripple.id}
            data-fx={ripple.fx}
            data-fy={ripple.fy}
            className="pointer-events-none absolute z-30 rounded-full border-[3px] border-[#007bff] -translate-1/2"
            style={{
              height: size,
              opacity: 1 - ripple.progress,
              width: size,
            }}
          />
        );
      })}

      <div
        ref={marker}
        className={cn(
          "pointer-events-none absolute z-20 size-6.5 rounded-full border-2 border-red-500 -translate-1/2",
          scene.marker ? "block" : "hidden",
        )}
      >
        <span className="absolute left-1/2 w-0.5 -translate-x-1/2 bg-red-500 -inset-y-1.5" />
        <span className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-red-500 -inset-x-1.5" />
      </div>

      <div
        ref={label}
        className={cn(
          "pointer-events-none absolute z-20 -translate-x-1/2 translate-y-10 rounded-md bg-slate-900 px-2 py-0.5 font-mono text-[11px] whitespace-nowrap text-white data-[low=true]:-translate-y-17.5",
          scene.marker ? "block" : "hidden",
        )}
      >
        {scene.marker?.label}
      </div>

      <div
        ref={popover}
        className={cn(
          "absolute z-20 w-65.5 gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-xs text-slate-900 shadow-[0_12px_30px_rgba(15,23,42,0.3)]",
          scene.popover ? "grid" : "hidden",
        )}
      >
        <b className="text-[12.5px]">{scene.popover?.title}</b>
        <p className="text-[11.5px] leading-snug text-slate-600">
          {scene.popover?.about}
        </p>
        <div className="flex items-center gap-1.5">
          X
          <span className="h-6 w-16 rounded-lg border border-slate-300 bg-white" />
          Y
          <span className="h-6 w-16 rounded-lg border border-slate-300 bg-white" />
        </div>
        <div className="flex gap-1.5">
          <span
            data-sim="pop-pick"
            className={cn(
              "flex-1 rounded-[5px] border border-zinc-300 bg-zinc-100 px-1.5 py-1 text-center transition-colors duration-200",
              scene.tapped.includes("pop-pick") &&
                "border-[#007bff] bg-[#cfe4ff]",
            )}
          >
            Pick on screen
          </span>
          <span className="flex-1 rounded-[5px] border border-zinc-300 bg-zinc-100 px-1.5 py-1 text-center">
            Clear
          </span>
        </div>
        {scene.popover?.users ? (
          <small className="text-[10.5px] text-slate-500">
            Used by: {scene.popover.users}
          </small>
        ) : null}
      </div>

      <div
        ref={dropdown}
        className={cn(
          "absolute z-20 rounded-md border border-slate-300 bg-white p-0.75 text-xs text-slate-900 shadow-[0_10px_24px_rgba(15,23,42,0.28)]",
          scene.dropdown ? "block" : "hidden",
        )}
      >
        {DROPDOWN_OPTIONS.map((option) => (
          <div
            key={option}
            data-sim={`dd-${option}`}
            className={cn(
              "rounded-lg px-2.5 py-0.75",
              scene.dropdown?.cur === option && "bg-[#e6eefb]",
              scene.tapped.includes(`dd-${option}`) && "bg-[#cfe4ff]",
            )}
          >
            {option}
          </div>
        ))}
      </div>

      <div
        ref={cursor}
        className={cn(
          "pointer-events-none absolute top-0 left-0 z-30 -mt-0.75 -ml-1.25 ease-in-out drop-shadow-md transition-transform",
          scene.cursor.warp ? "duration-150" : "duration-550",
        )}
      >
        <MouseArrow />
      </div>
    </div>
  );
}
