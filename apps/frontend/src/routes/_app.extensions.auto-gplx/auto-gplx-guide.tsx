import type { ReactNode } from "react";

import { ACTION_KEYS, type SimOs, type SimTab } from "./auto-gplx-timeline";

function B({ children }: { children: ReactNode }) {
  return <strong className="font-semibold text-foreground">{children}</strong>;
}

function Key({ children }: { children: ReactNode }) {
  return (
    <kbd className="rounded border border-b-2 border-slate-300 bg-white px-1 font-mono text-[11px] text-foreground">
      {children}
    </kbd>
  );
}

interface Guide {
  steps: ReactNode[];
  notes: ReactNode[];
}

/** The written guide of a tab: the steps to follow, and what is good to know. */
function guideOf(tab: SimTab, os: SimOs): Guide {
  const mac = os === "mac";
  const modifier = mac ? "Opt" : "Alt";
  const modifiers = mac
    ? "Opt, Shift, Ctrl or Cmd"
    : "Alt, Shift, Ctrl or the Windows key";
  const shortcuts = (
    <>
      {modifier}+{ACTION_KEYS.Done} is Done, {modifier}+{ACTION_KEYS.Retry} is
      Retry and {modifier}+{ACTION_KEYS.Practice} is Practice
    </>
  );

  if (tab === "click") {
    return {
      notes: [
        <>
          A click carries no modifier key: one made while you still hold{" "}
          {mac ? "Option or Command" : "Alt or the Windows key"} is not a
          modified click.
        </>,
        <>Only one tab runs at a time, and Esc stops it.</>,
      ],
      steps: [
        <>
          <B>Open Auto GPLX.</B>{" "}
          {mac ? (
            <>
              The first time, macOS asks for the Accessibility permission: allow
              it under System Settings, Privacy &amp; Security, Accessibility.
              The app starts working as soon as you do.
            </>
          ) : (
            <>Open it from the Start menu.</>
          )}
        </>,
        <>
          Press <B>Save position</B> and click the spot on your screen. The
          window steps aside and comes back with the position.
        </>,
        <>
          Pick <B>Timer</B> (hh:mm:ss between clicks) or <B>Always</B>{" "}
          (milliseconds between clicks), then <B>One-Click</B> or{" "}
          <B>Double-Click</B>.
        </>,
        <>
          Optional: <B>First clicks</B> are made as soon as you press Start,
          before the timer begins; <B>Click</B> plays a sound on each click
          {mac ? (
            <>
              , and <B>Camera</B> rings when a camera turns on
            </>
          ) : null}
          .
        </>,
        <>
          Press <B>Start Auto</B>. Press <Key>Esc</Key> to stop, from any app.
        </>,
      ],
    };
  }

  const keyboard = tab === "keyboard";
  const times = keyboard ? "presses its key" : "clicks its position";

  return {
    notes: [
      <>
        <B>Times</B> reads like <code>0 / 100</code>: the{" "}
        {keyboard ? "presses" : "clicks"} made so far, in silver and counting up
        by itself, and the number you set (0 keeps the step until you press
        Done).
      </>,
      keyboard ? (
        <>
          The key of the step under way is always in orange: it is the first one
          before anything runs, it goes down the list while the keys run, and it
          stays where it was when you cancel. Start Auto goes on from there,
          counting that step again from 0. The arrow beside Shortcut starts over
          from the first step with every count at 0.
        </>
      ) : (
        <>
          The number of the step under way is in orange, and the arrow beside
          Step starts over from the first step with every count at 0. Its
          Actions, shortcuts and positions are its own, not the Keyboard
          tab&apos;s.
        </>
      ),
      keyboard ? (
        <>
          Count says how many times the key was pressed, now and then. The steps
          cannot be moved, only added and taken out.
        </>
      ) : (
        <>
          Count says how many times it has clicked. Its steps cannot be moved,
          only added and taken out. Use it for the places that do not take keys.
        </>
      ),
      <>Only one tab runs at a time, and Esc stops it.</>,
    ],
    steps: [
      keyboard ? (
        <>
          Press <B>+ Add</B> for each step. Give it a <B>Shortcut</B> (a letter,
          a number, an arrow...), what it does when it begins (<B>Action</B>:
          none, Retry or Practice) and how many times it presses its key (
          <B>Times</B>).
        </>
      ) : (
        <>
          Press <B>+ Add</B> for each step. Press its <B>Position</B> to pick it
          on the screen, or type its X and Y, then give it an <B>Action</B>{" "}
          (none, Retry or Practice) and its <B>Times</B>.
        </>
      ),
      <>
        Under <B>Actions</B>, each shortcut has its keys and the spot it clicks:{" "}
        {shortcuts}. Press the keys of one and then the keys you want instead
        (with {modifiers}), and pick a spot on the screen or type its X and Y.
      </>,
      <>
        Press <B>Start Auto</B>.{" "}
        {keyboard
          ? "The window steps aside, so the keys go to the app that comes to the front."
          : "The window steps aside, and each click goes to its position."}
      </>,
      <>
        It all goes one {keyboard ? "click or key" : "click"} at a time, and
        nothing is counted while another waits. Every wait is one of 1.3, 1.6 or
        1.9 seconds, picked at random each time: a step waits and clicks its
        Action, waits and {times}, waits and presses the right arrow, and so on
        again and again.
      </>,
      <>
        When it has made its {keyboard ? "presses" : "clicks"} and pressed the
        arrow of the last, it waits and clicks <B>Done</B>, and the next step
        begins; after the last it is the first again. Press <Key>Esc</Key> to
        stop.
      </>,
    ],
  };
}

interface AutoGplxGuideProps {
  tab: SimTab;
  os: SimOs;
}

/** What the tour does not say: how to use the tab, in words, to be read. */
export default function AutoGplxGuide({ os, tab }: AutoGplxGuideProps) {
  const { notes, steps } = guideOf(tab, os);
  const name = tab[0].toUpperCase() + tab.slice(1);

  return (
    <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
      <div className="rounded-2xl border border-slate-200 bg-white/80 p-5 shadow-xs">
        <h3 className="mb-3 text-base font-semibold">
          How to use the {name} tab
        </h3>

        <ol className="grid gap-3">
          {steps.map((step, index) => (
            <li
              key={index}
              className="flex gap-3 text-sm text-muted-foreground"
            >
              <span
                aria-hidden="true"
                className="grid size-6 shrink-0 place-items-center rounded-full bg-blue-600 text-xs font-semibold text-white"
              >
                {index + 1}
              </span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white/80 p-5 shadow-xs">
        <h3 className="mb-3 text-base font-semibold">Good to know</h3>

        <ul className="grid list-disc gap-2.5 pl-5 text-sm text-muted-foreground marker:text-slate-400">
          {notes.map((note, index) => (
            <li key={index}>{note}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
