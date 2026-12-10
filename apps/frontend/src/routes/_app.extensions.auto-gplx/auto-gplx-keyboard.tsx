import { cn } from "@/utils/utils.class-names";

import type { SimOs } from "./auto-gplx-timeline";

interface Key {
  /** What the script calls the key: `data-sim="k-<id>"`, and what lights it. */
  id: string;
  label: string;
  /** How wide it is, in keys. */
  width: number;
}

const key = (id: string, label: string, width = 1): Key => ({
  id,
  label,
  width,
});
const letter = (character: string) => key(character, character.toUpperCase());

/** A standard keyboard of 65 keys (ANSI), with the arrows. */
function rowsOf(os: SimOs): Key[][] {
  const mac = os === "mac";
  const control = mac ? "⌃" : "ctrl";
  const option = mac ? "⌥ opt" : "alt";
  const command = mac ? "⌘ cmd" : "⊞ win";

  return [
    [
      key("Esc", "esc"),
      ..."1234567890".split("").map((digit) => key(digit, digit)),
      key("Minus", "-"),
      key("Equal", "="),
      key("Backspace", "⌫", 2),
    ],
    [
      key("Tab", "tab", 1.5),
      ..."qwertyuiop".split("").map(letter),
      key("LBracket", "["),
      key("RBracket", "]"),
      key("Backslash", "\\", 1.5),
    ],
    [
      key("Caps", "caps", 1.75),
      ..."asdfghjkl".split("").map(letter),
      key("Semicolon", ";"),
      key("Quote", "'"),
      key("Enter", "enter", 2.25),
    ],
    [
      key("LShift", "shift", 2.25),
      ..."zxcvbnm".split("").map(letter),
      key("Comma", ","),
      key("Period", "."),
      key("Slash", "/"),
      key("RShift", "shift", 1.75),
      key("ArrowUp", "↑"),
    ],
    [
      key("LControl", control, 1.25),
      key("LOption", option, 1.25),
      key("LCommand", command, 1.25),
      key("Space", "", 5.75),
      key("ROption", option, 1.25),
      key("RControl", control, 1.25),
      key("ArrowLeft", "←"),
      key("ArrowDown", "↓"),
      key("ArrowRight", "→"),
    ],
  ];
}

interface AutoGplxKeyboardProps {
  os: SimOs;
  /** The ids of the keys that are down. */
  lit: readonly string[];
}

/**
 * The keyboard of the tour. A key that is pressed lights up in the blue of the
 * app, so a person sees which key landed: Esc included.
 */
export default function AutoGplxKeyboard({ os, lit }: AutoGplxKeyboardProps) {
  return (
    <div className="grid gap-1 rounded-2xl border border-slate-200 bg-white p-2.5 shadow-xs lg:col-span-2">
      {rowsOf(os).map((row, index) => (
        <div key={index} className="flex gap-1">
          {row.map((item) => (
            <div
              key={item.id}
              data-sim={`k-${item.id}`}
              data-lit={lit.includes(item.id) ? "" : undefined}
              style={{ flex: `${item.width} 1 0` }}
              className={cn(
                "grid h-7.5 min-w-0 place-items-center overflow-hidden rounded-md border border-b-[3px] border-slate-300 bg-linear-to-b from-white to-slate-100 font-mono text-[11.5px] font-semibold whitespace-nowrap text-slate-700 transition-[transform,background-color,box-shadow] duration-75 select-none",
                item.label.length > 2 && "text-[10px] text-slate-500",
                lit.includes(item.id) &&
                  "translate-y-0.5 border-b border-[#0062cc] bg-[#007bff] bg-none text-white ring-[3px] ring-[#007bff]/25",
              )}
            >
              {item.label}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
