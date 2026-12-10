import { Check } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/utils/utils.class-names";

import type { Scene } from "./auto-gplx-scene";
import {
  ACTION_KEYS,
  ACTION_ROLES,
  SIM_TABS,
  type SimOs,
  type SimTab,
} from "./auto-gplx-timeline";

const BOX =
  "flex min-h-5.5 items-center overflow-hidden rounded-lg border border-zinc-300 bg-white px-1.5 py-0.5 whitespace-nowrap";
const BUTTON_BOX =
  "bg-linear-to-b from-white to-zinc-200 text-zinc-800 transition-[filter,transform] duration-200";
/** The ring a box takes when its text is taken, when it changes by itself, or when the mouse presses it. */
const FOCUS = "bg-blue-50 bg-none outline-2 -outline-offset-1 outline-blue-500";
const PRESSED = "translate-y-px brightness-90";
const SILVER = "text-[#8b93a1]";
const ORANGE = "text-[#ea6a00]";

interface WindowProps {
  scene: Scene;
  tab: SimTab;
  os: SimOs;
  modifier: "Opt" | "Alt";
}

/** The rows of a list that grows: the new one opens and fades in. */
export function Reveal({
  children,
  shown,
}: {
  children: ReactNode;
  shown: boolean;
}) {
  return (
    <div
      className={cn(
        "grid transition-[grid-template-rows,opacity] duration-500 motion-reduce:transition-none",
        shown ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0",
      )}
    >
      <div className="min-h-0 overflow-hidden">{children}</div>
    </div>
  );
}

function CheckBox({ checked, label }: { checked?: boolean; label: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span
        className={cn(
          "grid size-2.75 place-items-center rounded-xs border border-zinc-400 bg-white",
          checked && "border-[#007bff] bg-[#007bff]",
        )}
      >
        {checked ? (
          <Check aria-hidden="true" className="size-2 text-white" />
        ) : null}
      </span>
      {label}
    </span>
  );
}

function Extensions({
  count,
  os,
}: {
  /** The Keyboard and Pointer tabs have Count, and the Click tab the sound of its clicks. */
  count: boolean;
  os: SimOs;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 text-[11.5px] text-zinc-700">
      <span className={SILVER}>Extensions</span>
      <CheckBox label={count ? "Count" : "Click"} />
      {os === "mac" ? <CheckBox checked label="Camera" /> : null}
    </div>
  );
}

function StartButton({ scene }: { scene: Scene }) {
  return (
    <div
      data-sim="start"
      className={cn(
        "grid h-7.5 place-items-center rounded-lg border border-[#007bff] bg-[#007bff] text-white transition-colors duration-200",
        scene.button.red && "border-red-500 bg-red-500",
        scene.tapped.includes("start") && "brightness-90",
      )}
    >
      {scene.button.label}
    </div>
  );
}

function Segments({
  scene,
  group,
  options,
}: {
  scene: Scene;
  group: "mode" | "type";
  options: readonly string[];
}) {
  const selected = scene.segments[group];

  return (
    <div className="inline-flex">
      {options.map((option, index) => {
        const id = `seg-${group}-${option.split("-")[0]}`;
        const on = selected === option.split("-")[0];

        return (
          <div
            key={option}
            data-sim={id}
            className={cn(
              "min-h-5.5 border border-zinc-300 px-2 py-0.5 text-[11.5px] whitespace-nowrap",
              BUTTON_BOX,
              index === 0 ? "rounded-l-lg" : "-ml-px rounded-r-lg",
              on && "border-[#7aaef0] bg-[#cfe3ff] bg-none font-semibold",
              scene.tapped.includes(id) && PRESSED,
            )}
          >
            {option}
          </div>
        );
      })}
    </div>
  );
}

/** The box of a number that the app counts: made so far in silver, then the number to make. */
function Times({ scene, row }: { scene: Scene; row: number }) {
  const id = `t-${row}`;

  return (
    <div
      data-sim={id}
      className={cn(
        BOX,
        "gap-1 transition-colors duration-300",
        (scene.highlighted === id || scene.flashing.includes(id)) && FOCUS,
      )}
    >
      <span className={SILVER}>{scene.made[row]} /</span>
      <span
        className={cn(
          "font-semibold",
          scene.highlighted === id && "bg-blue-200",
        )}
      >
        {scene.fields[id]}
      </span>
    </div>
  );
}

function Action({ scene, row }: { scene: Scene; row: number }) {
  const id = `sel-${row}`;

  return (
    <div
      data-sim={id}
      className={cn(
        BOX,
        BUTTON_BOX,
        "justify-between transition-colors duration-300 after:text-[9px] after:text-zinc-500 after:content-['▾']",
        scene.flashing.includes(id) && FOCUS,
        scene.tapped.includes(id) &&
          "outline-2 outline-offset-1 outline-[#007bff]",
      )}
    >
      {scene.fields[id]}
    </div>
  );
}

function Chip({
  id,
  scene,
  className,
}: {
  id: string;
  scene: Scene;
  className?: string;
}) {
  return (
    <div
      data-sim={id}
      className={cn(
        BOX,
        BUTTON_BOX,
        "justify-center text-[10.5px]",
        scene.flashing.includes(id) && FOCUS,
        scene.tapped.includes(id) && PRESSED,
        className,
      )}
    >
      {scene.fields[id]}
    </div>
  );
}

/** Done, Retry and Practice: the key of each, and the spot it clicks. */
function Actions({
  modifier,
  scene,
}: {
  modifier: "Opt" | "Alt";
  scene: Scene;
}) {
  return (
    <>
      <div className="mt-0.5 text-[12.5px] font-bold">Actions</div>
      <div
        className={cn(
          "grid grid-cols-[70px_66px_1fr] gap-1.5 text-[10.5px]",
          SILVER,
        )}
      >
        <span>Action</span>
        <span>Shortcut</span>
        <span>Position</span>
      </div>
      {ACTION_ROLES.map((role) => (
        <div
          key={role}
          className="grid grid-cols-[70px_66px_1fr] items-center gap-1.5"
        >
          <div className={cn(BOX, "px-1.75")}>{role}</div>
          <div className={cn(BOX, BUTTON_BOX, "justify-center text-[10.5px]")}>
            {modifier}+{ACTION_KEYS[role]}
          </div>
          <Chip id={`ap-${role}`} scene={scene} />
        </div>
      ))}
    </>
  );
}

function Heading({ children }: { children: string }) {
  return (
    <div className="mt-0.5 flex items-center justify-between text-[12.5px] font-bold">
      {children}
      <span
        data-sim="add"
        className="rounded-[5px] border border-zinc-300 bg-zinc-100 px-2.5 py-0.5 text-[11.5px] font-normal"
      >
        + Add
      </span>
    </div>
  );
}

function ClickPane({ scene, os }: { scene: Scene; os: SimOs }) {
  const typing = scene.highlighted === "f-time";

  return (
    <>
      <div className="grid grid-cols-[62px_1fr] items-center gap-1.5">
        <span>Click every</span>
        <div className="flex items-center gap-1.5">
          <Segments group="mode" options={["Timer", "Always"]} scene={scene} />
          <div
            data-sim="f-time"
            className={cn(
              BOX,
              "w-18.5",
              (typing || scene.tapped.includes("f-time")) && FOCUS,
            )}
          >
            {scene.fields["f-time"]}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-[62px_1fr] items-center gap-1.5">
        <span>Click type</span>
        <Segments
          group="type"
          options={["One-Click", "Double-Click"]}
          scene={scene}
        />
      </div>

      <div className="grid grid-cols-[62px_1fr] items-center gap-1.5">
        <span />
        <div className="flex items-center gap-3 text-[11.5px] text-zinc-700">
          <CheckBox label="Click" />
          {os === "mac" ? <CheckBox checked label="Camera" /> : null}
        </div>
      </div>

      <div
        data-sim="save"
        className={cn(
          "grid h-7.5 place-items-center rounded-lg border border-zinc-300 transition-[filter,transform] duration-200",
          "bg-linear-to-b from-white to-zinc-200 text-zinc-800",
          scene.tapped.includes("save") && PRESSED,
        )}
      >
        {scene.fields.save}
      </div>

      <StartButton scene={scene} />
    </>
  );
}

function StepsPane({
  modifier,
  os,
  scene,
  tab,
}: Pick<WindowProps, "modifier" | "os" | "scene"> & {
  tab: "keyboard" | "pointer";
}) {
  const keyboard = tab === "keyboard";
  const columns = keyboard
    ? "grid-cols-[62px_80px_1fr]"
    : "grid-cols-[30px_62px_1fr_74px]";

  return (
    <>
      <Heading>{keyboard ? "Steps" : "Pointers"}</Heading>

      <div className={cn("grid gap-1.5 text-[10.5px]", columns, SILVER)}>
        {keyboard ? (
          <>
            <span>Shortcut ↻</span>
            <span>Action</span>
            <span>Times</span>
          </>
        ) : (
          <>
            <span>Step ↻</span>
            <span>Action</span>
            <span>Position</span>
            <span>Times</span>
          </>
        )}
      </div>

      <div>
        {[0, 1, 2].map((row) => {
          const active = scene.active === row;

          return (
            <Reveal key={row} shown={row < scene.rows}>
              <div className={cn("grid items-center gap-1.5 py-0.75", columns)}>
                {keyboard ? (
                  <div
                    data-sim={`key-${row}`}
                    className={cn(
                      BOX,
                      "transition-colors duration-300",
                      active && ORANGE,
                      (scene.highlighted === `key-${row}` ||
                        scene.flashing.includes(`key-${row}`)) &&
                        FOCUS,
                    )}
                  >
                    {scene.fields[`key-${row}`]}
                  </div>
                ) : (
                  <span className={cn("font-semibold", active && ORANGE)}>
                    {row + 1}
                  </span>
                )}

                <Action scene={scene} row={row} />

                {keyboard ? null : <Chip id={`chip-${row}`} scene={scene} />}

                <Times scene={scene} row={row} />
              </div>
            </Reveal>
          );
        })}
      </div>

      <Actions modifier={modifier} scene={scene} />
      <Extensions count os={os} />
      <StartButton scene={scene} />
    </>
  );
}

/** The window of the app, as it looks on a Mac and on Windows: the same, in a light palette. */
export default function AutoGplxWindow({
  modifier,
  os,
  scene,
  tab,
}: WindowProps) {
  return (
    <div
      data-sim="win"
      className={cn(
        "w-77.5 max-w-full self-start overflow-hidden rounded-[10px] border border-zinc-300 bg-[#f3f3f3] font-sans text-[12.5px] leading-tight text-zinc-800 shadow-xl transition-[opacity,transform,filter] duration-300 motion-reduce:transition-none",
        scene.faded && "scale-[0.97] opacity-30 grayscale-[0.4]",
      )}
    >
      <div className="flex items-center gap-1.5 border-b border-zinc-300 bg-linear-to-b from-zinc-100 to-zinc-200 px-2.5 py-2 text-xs text-zinc-600">
        <span className="size-2.75 rounded-full bg-[#ff5f57]" />
        <span className="size-2.75 rounded-full bg-[#febc2e]" />
        <span className="size-2.75 rounded-full bg-[#28c840]" />
        <span className="mx-auto -translate-x-5.5">Auto GPLX</span>
      </div>

      <div className="mt-2.5 flex justify-center gap-0.5">
        {SIM_TABS.map((name) => (
          <span
            key={name}
            className={cn(
              "rounded-t-[5px] border border-b-0 border-zinc-300 bg-zinc-200 px-2.75 py-0.75 text-[11.5px] capitalize",
              name === tab && "bg-[#fafafa]",
            )}
          >
            {name}
          </span>
        ))}
      </div>

      <div className="mx-2.5 mb-2.5 grid gap-1.5 border border-zinc-300 bg-[#fafafa] p-2.5">
        {tab === "click" ? (
          <ClickPane scene={scene} os={os} />
        ) : (
          <StepsPane modifier={modifier} os={os} scene={scene} tab={tab} />
        )}
      </div>
    </div>
  );
}
