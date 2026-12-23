import { Check } from "lucide-react";
import { tv } from "tailwind-variants";

import Flex from "@/components/ui/flex";

import type { Scene } from "../utils/auto-gplx-scene";
import {
  ACTION_KEYS,
  ACTION_ROLES,
  MODIFIER,
  SIM_TABS,
  type SimTab,
} from "../utils/auto-gplx-timeline";

const frame = tv({
  base: "w-77.5 max-w-full self-start overflow-hidden rounded-[10px] border border-zinc-300 bg-[#f3f3f3] font-sans text-[12.5px] leading-tight text-zinc-800 shadow-xl transition-[opacity,transform,filter] duration-300 motion-reduce:transition-none",
  variants: {
    faded: { true: "scale-[0.97] opacity-30 grayscale-[0.4]" },
  },
});

const tabName = tv({
  base: "rounded-t-[5px] border border-b-0 border-zinc-300 bg-zinc-200 px-2.75 py-0.75 text-[11.5px] capitalize",
  variants: { selected: { true: "bg-[#fafafa]" } },
});

/** A box with a value. It takes a ring when its text is taken, when it changes by itself, or when the mouse presses it. */
const box = tv({
  base: "flex min-h-5.5 items-center overflow-hidden rounded-lg border border-zinc-300 bg-white px-1.5 py-0.5 whitespace-nowrap",
  variants: {
    focused: {
      true: "bg-blue-50 bg-none outline-2 -outline-offset-1 outline-blue-500",
    },
  },
});

/** What looks like a button: lower and darker while the mouse holds it. */
const pressable = tv({
  base: "bg-linear-to-b from-white to-zinc-200 text-zinc-800 transition-[filter,transform] duration-200",
  variants: { pressed: { true: "translate-y-px brightness-90" } },
});

const segment = tv({
  extend: pressable,
  base: "min-h-5.5 border border-zinc-300 px-2 py-0.5 text-[11.5px] whitespace-nowrap",
  variants: {
    first: { true: "rounded-l-lg", false: "-ml-px rounded-r-lg" },
    selected: {
      true: "border-[#7aaef0] bg-[#cfe3ff] bg-none font-semibold",
    },
  },
});

const startButton = tv({
  base: "grid h-7.5 place-items-center rounded-lg border border-[#007bff] bg-[#007bff] text-white transition-colors duration-200",
  variants: {
    red: { true: "border-red-500 bg-red-500" },
    pressed: { true: "brightness-90" },
  },
});

const checkMark = tv({
  base: "grid size-2.75 place-items-center rounded-xs border border-zinc-400 bg-white",
  variants: { checked: { true: "border-[#007bff] bg-[#007bff]" } },
});

const timesValue = tv({
  base: "font-semibold",
  variants: { highlighted: { true: "bg-blue-200" } },
});

const silver = tv({ base: "text-[#8b93a1]" });

/** The name and the controls of a row of the Click tab: wide enough for "Click every" and "Extensions" on one line. */
const clickRow = tv({
  base: "grid grid-cols-[68px_1fr] items-center gap-1.5",
});

interface WindowProps {
  scene: Scene;
  tab: SimTab;
}

function CheckBox({ checked, label }: { checked?: boolean; label: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span className={checkMark({ checked })}>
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
}: {
  /** The Pointer tab has Count, and the Click tab the sound of its clicks. */
  count: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 text-[11.5px] text-zinc-700">
      <span className={silver()}>Extensions</span>
      <CheckBox label={count ? "Count" : "Click"} />
      <CheckBox checked label="Camera" />
    </div>
  );
}

function StartButton({ scene }: { scene: Scene }) {
  return (
    <div
      data-sim="start"
      className={startButton({
        pressed: scene.tapped.includes("start"),
        red: scene.button.red,
      })}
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

        return (
          <div
            key={option}
            data-sim={id}
            className={segment({
              first: index === 0,
              pressed: scene.tapped.includes(id),
              selected: selected === option.split("-")[0],
            })}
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
      className={box({
        focused: scene.highlighted === id || scene.flashing.includes(id),
        className: "gap-1 transition-colors duration-300",
      })}
    >
      <span className={silver()}>{scene.made[row]} /</span>
      <span className={timesValue({ highlighted: scene.highlighted === id })}>
        {scene.fields[id]}
      </span>
    </div>
  );
}

function Chip({ id, scene }: { id: string; scene: Scene }) {
  return (
    <div
      data-sim={id}
      className={pressable({
        pressed: scene.tapped.includes(id),
        className: box({
          focused: scene.flashing.includes(id),
          className: "justify-center text-[10.5px]",
        }),
      })}
    >
      {scene.fields[id]}
    </div>
  );
}

/** Done and Practice: the key of each, and the spot it clicks. */
function Actions({ scene }: { scene: Scene }) {
  return (
    <>
      <div className="mt-0.5 text-[12.5px] font-bold">Actions</div>
      <div
        className={silver({
          className: "grid grid-cols-[70px_66px_1fr] gap-1.5 text-[10.5px]",
        })}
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
          <div className={box({ className: "px-1.75" })}>{role}</div>
          <div
            className={pressable({
              className: box({ className: "justify-center text-[10.5px]" }),
            })}
          >
            {MODIFIER}+{ACTION_KEYS[role]}
          </div>
          <Chip id={`ap-${role}`} scene={scene} />
        </div>
      ))}
    </>
  );
}

function ClickPane({ scene }: { scene: Scene }) {
  return (
    <>
      <div className={clickRow()}>
        <span>Click every</span>
        <div className="flex items-center gap-1.5">
          <Segments group="mode" options={["Timer", "Always"]} scene={scene} />
          <div
            data-sim="f-time"
            className={box({
              focused:
                scene.highlighted === "f-time" ||
                scene.tapped.includes("f-time"),
              className: "w-18.5",
            })}
          >
            {scene.fields["f-time"]}
          </div>
        </div>
      </div>

      <div className={clickRow()}>
        <span>Click type</span>
        <Segments
          group="type"
          options={["One-Click", "Double-Click"]}
          scene={scene}
        />
      </div>

      <div className={clickRow()}>
        <span>Extensions</span>
        <div className="flex items-center gap-3 text-[11.5px] text-zinc-700">
          <CheckBox label="Click" />
          <CheckBox checked label="Camera" />
        </div>
      </div>

      <div
        data-sim="save"
        className={pressable({
          pressed: scene.tapped.includes("save"),
          className:
            "grid h-7.5 place-items-center rounded-lg border border-zinc-300",
        })}
      >
        {scene.fields.save}
      </div>

      <StartButton scene={scene} />
    </>
  );
}

function StepsPane({ scene }: { scene: Scene }) {
  return (
    <>
      <Flex className="items-center gap-3">
        <span className="font-bold">Times ↻</span>

        <Times scene={scene} row={0} />
      </Flex>

      <Actions scene={scene} />
      <Extensions count />
      <StartButton scene={scene} />
    </>
  );
}

/** The window of the app, as it looks on a Mac, in a light palette. */
export default function AutoGplxWindow({ scene, tab }: WindowProps) {
  return (
    <div data-sim="win" className={frame({ faded: scene.faded })}>
      <div className="flex items-center gap-1.5 border-b border-zinc-300 bg-linear-to-b from-zinc-100 to-zinc-200 px-2.5 py-2 text-xs text-zinc-600">
        <span className="size-2.75 rounded-full bg-[#ff5f57]" />
        <span className="size-2.75 rounded-full bg-[#febc2e]" />
        <span className="size-2.75 rounded-full bg-[#28c840]" />
        <span className="mx-auto -translate-x-5.5">Auto GPLX</span>
      </div>

      <div className="mt-2.5 flex justify-center gap-0.5">
        {SIM_TABS.map((name) => (
          <span key={name} className={tabName({ selected: name === tab })}>
            {name}
          </span>
        ))}
      </div>

      <div className="mx-2.5 mb-2.5 grid gap-1.5 border border-zinc-300 bg-[#fafafa] p-2.5">
        {tab === "click" ? (
          <ClickPane scene={scene} />
        ) : (
          <StepsPane scene={scene} />
        )}
      </div>
    </div>
  );
}
