/**
 * The script of the tour of the Auto GPLX page: what happens in the window of
 * the app, on the screen and on the keyboard, and when, for each tab.
 *
 * It is not a recording. It is a list of events (a mouse that goes to a box, a
 * value that changes, a key that lands) that is worked out here, once, with the
 * same rules the app runs by: the order of the steps of a run is `StepPhases`
 * of `key_sequence.py` (one thing at a time, and every wait one of 1.3, 1.6 or
 * 1.9 seconds picked at random). The random numbers come from a fixed seed, so
 * the tour is the same every time it plays.
 *
 * The page shows it by asking `sceneAt` (see auto-gplx-scene.ts) what the
 * scene is at a second of the script.
 */

/** The waits of a run, in seconds: the one list of the Keyboard and Pointer tabs. */
export const STEP_DELAYS = [1.3, 1.6, 1.9] as const;

export type SimTab = "click" | "keyboard" | "pointer";
export type SimOs = "mac" | "win";
/** What a step does when it begins: the list of its Action. */
export type StepAction = "none" | "Retry" | "Practice";
/** The three shortcuts that click a spot. */
export type ActionRole = "Done" | "Retry" | "Practice";
export type PadId = "A" | "B" | "C";

export const SIM_TABS: readonly SimTab[] = ["click", "keyboard", "pointer"];
export const ACTION_ROLES: readonly ActionRole[] = [
  "Done",
  "Retry",
  "Practice",
];
export const PAD_IDS: readonly PadId[] = ["A", "B", "C"];

/** Where each shortcut of the Actions clicks, as its Position box says it (a screen of 1280 by 720). */
export const ACTION_TEXT: Record<ActionRole, string> = {
  Done: "X=1120, Y=620",
  Practice: "X=160, Y=620",
  Retry: "X=640, Y=620",
};

/** Where each position of the Pointer tab clicks. */
export const PAD_TEXT: Record<PadId, string> = {
  A: "X=320, Y=360",
  B: "X=640, Y=360",
  C: "X=960, Y=360",
};

/** The spot of the Click tab, in the middle of the screen. */
export const SAVED_POSITION = "X=640, Y=360";

/** The keys of the three shortcuts, which `Opt` (or `Alt`) is held with. */
export const ACTION_KEYS: Record<ActionRole, string> = {
  Done: "/",
  Practice: ",",
  Retry: ".",
};

const ACTION_ABOUT: Record<ActionRole, string> = {
  Done: "Clicks its spot, then goes on to the next step",
  Practice: "Clicks its spot",
  Retry: "Clicks its spot",
};

const STEP_ABOUT =
  "Where this step clicks, over and over, as many times as it is asked";

type Phase = "action" | "press" | "arrow" | "done";

interface Base {
  t: number;
}

export type SimEvent =
  | (Base & { k: "stage"; i: number })
  /** The window of the app goes faint (`off`), as it does when it steps aside, or comes back. */
  | (Base & { k: "win"; v: "on" | "off" })
  /** The mouse goes to the middle of an element (`fx` and `fy` are fractions of it). `warp`: at once, the way the app moves it. */
  | (Base & {
      k: "cursor";
      id: string;
      warp?: boolean;
      fx?: number;
      fy?: number;
    })
  /** A press of the mouse where it is. `id`: the element that takes it. */
  | (Base & { k: "tap"; id?: string })
  /** A click made by the app, where the mouse is; `n` of them, 0.2 s apart. */
  | (Base & { k: "ripple"; n: number })
  /** The element a click or a key of the app landed on. */
  | (Base & { k: "hit"; id: string })
  | (Base & { k: "marker"; el: string; label: string })
  | (Base & { k: "markeroff" })
  /** A box takes a value. `flash`: it changes by itself, with no mouse. */
  | (Base & { k: "set"; id: string; v: string; flash?: boolean })
  /** The text of a box is taken (the box is pressed): the next `set` replaces it. */
  | (Base & { k: "hl"; id: string })
  | (Base & { k: "seg"; g: "mode" | "type"; v: string })
  | (Base & { k: "btn"; label: string; red: boolean })
  | (Base & {
      k: "pop";
      anchor: string;
      title: string;
      about: string;
      users: string | null;
    })
  | (Base & { k: "popclose" })
  | (Base & { k: "dd"; anchor: string; cur: StepAction })
  | (Base & { k: "ddclose" })
  /** + Add: the third step. */
  | (Base & { k: "addrow" })
  /** A key of the keyboard lands (`id` is the id of the key of the keyboard). */
  | (Base & { k: "key"; id: string })
  | (Base & { k: "count"; id: string; v: number })
  | (Base & { k: "stat"; id: "n" | "r" | "a"; v: number })
  /** The presses or clicks a step has made so far (the silver of its Times). */
  | (Base & { k: "made"; row: number; v: number })
  /** The step under way (the orange one). */
  | (Base & { k: "active"; row: number })
  | (Base & { k: "log"; text: string; tone?: "act" | "done" })
  | (Base & { k: "runstart" })
  | (Base & { k: "runstop" });

export interface Chapter {
  t: number;
  title: string;
  caption: string;
}

/** A wait of a run, to show how long is left of it. */
export interface Wait {
  from: number;
  to: number;
  label: string;
}

/** A step of the list of the tab of the tour, as it is when the run goes. */
export interface DemoStep {
  action: StepAction;
  times: number;
  /** The key it presses (Keyboard tab). */
  key: string | null;
  /** The position it clicks (Pointer tab). */
  pad: PadId | null;
}

export interface Timeline {
  tab: SimTab;
  os: SimOs;
  events: SimEvent[];
  waits: Wait[];
  chapters: Chapter[];
  duration: number;
  /** `Opt` on a Mac, `Alt` on Windows. */
  modifier: "Opt" | "Alt";
  steps: DemoStep[];
}

/** 00:05.8, the way the Elapsed of the screen and the log read. */
export function formatElapsed(seconds: number) {
  const s = Math.max(0, seconds);
  const minutes = Math.floor(s / 60);

  return `${String(minutes).padStart(2, "0")}:${(s - minutes * 60).toFixed(1).padStart(4, "0")}`;
}

/** A small, fixed-seed generator: the same numbers every time. */
function mulberry32(seed: number) {
  let a = seed | 0;

  return () => {
    a = (a + 0x6d2b79f5) | 0;

    let t = Math.imul(a ^ (a >>> 15), 1 | a);

    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;

    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * What fires by itself in a run of steps, one thing after the other, and never
 * two at once: a port of `StepPhases` (key_sequence.py). A step begins; if it
 * has an Action, a wait and then the Action; a wait and then its key or its
 * click; a wait and then the right arrow, and again, until its Times are made;
 * then a wait and Done, and the next step begins (the first again after the
 * last).
 */
class StepPhases {
  index = 0;
  clicks = 0;
  onBegin: ((now: number) => void) | null = null;

  private first = true;
  private generation = 0;
  private seen: number | null = null;
  private pending: { what: Phase; at: number } | null = null;
  private doneAt: number | null = null;
  private readonly steps: DemoStep[];
  private readonly pick: () => number;
  private readonly waited: number;
  private readonly onWait: (from: number, to: number, what: Phase) => void;

  constructor(
    steps: DemoStep[],
    pick: () => number,
    waited: number,
    onWait: (from: number, to: number, what: Phase) => void,
  ) {
    this.steps = steps;
    this.pick = pick;
    this.waited = waited;
    this.onWait = onWait;
  }

  /** What is due at `now`, if anything. */
  due(now: number): Phase | null {
    const step = this.steps[this.index];

    if (this.generation !== this.seen) {
      this.seen = this.generation;

      let wait = this.pick();

      // The window steps aside for a second after Start, and that is waited too.
      if (this.first) wait = Math.max(0, wait - this.waited);

      this.first = false;
      this.clicks = 0;
      this.doneAt = null;
      this.onBegin?.(now);

      if (step.action !== "none") this.schedule(now, "action", now + wait);
      else this.schedule(now, "press", now + this.pick());
    }

    if (this.pending && now >= this.pending.at) return this.pending.what;
    if (this.doneAt !== null && now >= this.doneAt) return "done";

    return null;
  }

  /** What was due has been done. */
  completed(what: Phase, now: number) {
    const step = this.steps[this.index];

    if (what === "done") {
      this.pending = null;

      return;
    }

    if (what === "press") {
      this.clicks += 1;
      this.schedule(now, "arrow", now + this.pick());

      return;
    }

    if (what === "arrow" && step.times > 0 && step.times <= this.clicks) {
      this.pending = null;
      this.doneAt = now + this.pick();
      this.onWait(now, this.doneAt, "done");

      return;
    }

    this.schedule(now, "press", now + this.pick());
  }

  /** Done has run: the next step, and the first again after the last. */
  advance() {
    this.index = (this.index + 1) % this.steps.length;
    this.generation += 1;
  }

  /** When the next thing is due. */
  next(): number | null {
    const times: number[] = [];

    if (this.pending) times.push(this.pending.at);
    if (this.doneAt !== null) times.push(this.doneAt);

    return times.length ? Math.min(...times) : null;
  }

  private schedule(now: number, what: Phase, at: number) {
    this.pending = { at, what };
    this.onWait(now, at, what);
  }
}

const WAIT_LABELS = {
  Keyboard: {
    action: "next action",
    arrow: "next arrow-right",
    done: "Done",
    press: "next key",
  },
  Pointer: {
    action: "next action",
    arrow: "next arrow-right",
    done: "Done",
    press: "next click",
  },
} as const;

/** The key of the keyboard that a key of a step lights (letters are written in lower case). */
export function keyId(key: string) {
  return key.length === 1 ? key.toLowerCase() : key;
}

/** The script of the tour of one tab, for one system. */
export function buildTimeline(tab: SimTab, os: SimOs): Timeline {
  const events: SimEvent[] = [];
  const waits: Wait[] = [];
  const chapters: Chapter[] = [];
  const modifier = os === "mac" ? "Opt" : "Alt";

  const stage = (t: number, title: string, caption: string) => {
    chapters.push({ caption, t, title });
    events.push({ i: chapters.length - 1, k: "stage", t });
  };

  /** The mouse goes to an element (it takes 0.55 s to get there). */
  const move = (t: number, id: string, warp = false) => {
    events.push({ id, k: "cursor", t, warp });
  };

  /** The mouse goes to an element and presses it. Returns when the next thing may begin. */
  const visit = (t: number, id: string) => {
    move(t, id);
    events.push({ id, k: "tap", t: t + 0.6 });

    return t + 0.75;
  };

  /** Press a box, its text is taken, and the new one is typed. */
  const edit = (t: number, id: string, v: string) => {
    const next = visit(t, id);

    events.push({ id, k: "hl", t: next });
    events.push({ id, k: "set", t: next + 0.3, v });

    return next + 0.55;
  };

  /** The same change, in another step: it happens by itself, with no mouse. */
  const flash = (t: number, id: string, v: string) => {
    events.push({ flash: true, id, k: "set", t, v });
  };

  /** Open the list of an Action and choose from it. */
  const choose = (t: number, id: string, cur: StepAction, v: StepAction) => {
    const opened = visit(t, id);

    events.push({ anchor: id, cur, k: "dd", t: opened });

    const picked = visit(opened + 0.15, `dd-${v}`);

    events.push({ k: "ddclose", t: picked });
    events.push({ id, k: "set", t: picked, v });

    return picked + 0.15;
  };

  /**
   * Press the Position of a step or of an Action: its popover opens, Pick on
   * screen is pressed, the window steps aside, the spot is clicked, and the
   * window comes back with the position.
   */
  const pickSpot = (
    t: number,
    chip: string,
    pop: { title: string; about: string; users: string | null },
    target: string,
    text: string,
  ) => {
    const opened = visit(t, chip);

    events.push({ anchor: chip, k: "pop", t: opened, ...pop });

    const pressed = visit(opened + 0.2, "pop-pick");

    events.push({ k: "popclose", t: pressed });
    events.push({ k: "win", t: pressed, v: "off" });
    events.push({ k: "markeroff", t: pressed });
    move(pressed + 0.1, target);
    events.push({ k: "tap", t: pressed + 0.7 });
    events.push({ id: target, k: "hit", t: pressed + 0.7 });
    events.push({ el: target, k: "marker", label: text, t: pressed + 0.7 });
    events.push({ k: "win", t: pressed + 1, v: "on" });
    events.push({ id: chip, k: "set", t: pressed + 1.05, v: text });

    return pressed + 1.3;
  };

  /** Esc is pressed: the mouse goes to the key and presses it, and the run stops. */
  const stopRun = (t: number) => {
    move(t, "k-Esc");
    events.push({ id: "k-Esc", k: "tap", t: t + 0.6 });
    events.push({ id: "Esc", k: "key", t: t + 0.6 });
    events.push({ k: "runstop", t: t + 0.6 });
    events.push({ k: "btn", label: "Start Auto", red: false, t: t + 0.6 });
    events.push({ k: "log", t: t + 0.6, text: "ESC → stopped", tone: "done" });
    events.push({ k: "win", t: t + 0.9, v: "on" });

    return t + 0.9;
  };

  const finish = (end: number, steps: DemoStep[]): Timeline => {
    events.sort((a, b) => a.t - b.t);

    return {
      chapters,
      duration: end,
      events,
      modifier,
      os,
      steps,
      tab,
      waits,
    };
  };

  if (tab === "click") {
    stage(
      0,
      "Save position",
      "Press Save position, then click the spot on your screen. The window steps aside and comes back with the position.",
    );

    let t = visit(0.3, "save");

    events.push({ k: "win", t, v: "off" });
    move(t + 0.1, "zone");
    events.push({ k: "tap", t: t + 0.8 });
    events.push({
      el: "zone",
      k: "marker",
      label: SAVED_POSITION,
      t: t + 0.8,
    });
    events.push({ k: "win", t: t + 1.3, v: "on" });
    events.push({
      id: "save",
      k: "set",
      t: t + 1.4,
      v: `Position saved · ${SAVED_POSITION}`,
    });

    stage(
      t + 2,
      "Timer or Always",
      "Timer clicks every hh:mm:ss. Always clicks every few milliseconds. Here: every 2 seconds.",
    );
    t = visit(t + 2.2, "seg-mode-Timer");
    events.push({ g: "mode", k: "seg", t: t - 0.2, v: "Timer" });
    t = visit(t + 0.1, "f-time");

    const time = "00:00:02";

    for (let i = 1; i <= time.length; i += 1) {
      events.push({
        id: "f-time",
        k: "set",
        t: t + i * 0.1,
        v: time.slice(0, i),
      });
    }

    t += time.length * 0.1;

    stage(
      t + 0.4,
      "One-Click or Double-Click",
      "Double-Click makes two clicks each time, so the counter goes up by two.",
    );
    t = visit(t + 0.6, "seg-type-Double");
    events.push({ g: "type", k: "seg", t: t - 0.2, v: "Double" });

    stage(
      t + 0.4,
      "Start Auto",
      "The button turns red: Cancel (ESC). Each click lands on the saved position, and the counter and the timer count up.",
    );
    t = visit(t + 0.6, "start");
    events.push({ k: "markeroff", t: t - 0.15 });

    const start = t - 0.15;
    const interval = 2;

    events.push({ k: "btn", label: "Cancel (ESC)", red: true, t: start });
    events.push({ k: "runstart", t: start });
    events.push({ id: "n", k: "stat", t: start, v: 0 });

    let clicks = 0;

    for (let round = 1; round <= 4; round += 1) {
      const at = start + interval * round;

      waits.push({ from: at - interval, label: "next click", to: at });
      move(at, "zone", true);
      events.push({ k: "ripple", n: 2, t: at + 0.1 });
      events.push({ id: "zone", k: "hit", t: at + 0.1 });
      clicks += 2;
      events.push({ id: "zone", k: "count", t: at + 0.1, v: clicks });
      events.push({ id: "n", k: "stat", t: at + 0.1, v: clicks });
      events.push({
        k: "log",
        t: at + 0.1,
        text: `${formatElapsed(at - start)}  2 clicks ×${round}`,
        tone: "act",
      });
    }

    const esc = start + interval * 4 + 0.6;

    stage(
      esc,
      "Press ESC to stop",
      "ESC works from any app. The mouse goes to the Esc key: the run stops and the counter keeps its number.",
    );

    return finish(stopRun(esc + 0.3) + 3.2, []);
  }

  // The Keyboard and the Pointer tabs are one loop.
  const random = mulberry32(tab === "keyboard" ? 5 : 21);
  const pick = () => STEP_DELAYS[Math.floor(random() * STEP_DELAYS.length)];
  const keyboard = tab === "keyboard";
  const labels = keyboard ? WAIT_LABELS.Keyboard : WAIT_LABELS.Pointer;
  const steps: DemoStep[] = keyboard
    ? [
        { action: "Practice", key: "1", pad: null, times: 3 },
        { action: "Retry", key: "2", pad: null, times: 2 },
        { action: "none", key: "a", pad: null, times: 1 },
      ]
    : [
        { action: "Retry", key: null, pad: "A", times: 3 },
        { action: "none", key: null, pad: "B", times: 2 },
        { action: "Practice", key: null, pad: "C", times: 1 },
      ];

  stage(
    0,
    "Add and set the steps",
    keyboard
      ? "The app starts with two steps: Shortcut 1 and 2, no Action, Times 0 (no limit). Press + Add for a third. Then change an Action (none to Practice), the Times (0 to 3) and a Shortcut (3 to a). The other steps are set the same way."
      : "The app starts with two steps: no Position, no Action, Times 0 (no limit). Press + Add for a third. Pick each Position, and change an Action (none to Retry) and the Times (0 to 3). The other steps are set the same way.",
  );

  let t = visit(0.3, "add");

  events.push({ k: "addrow", t: t - 0.15 });

  // Each kind of box is changed once with the mouse; the same box of the other steps changes by itself.
  let shownAction = false;
  let shownTimes = false;

  steps.forEach((step, i) => {
    // A new step has its number as its key.
    if (step.key !== null && step.key !== String(i + 1)) {
      t = edit(t, `key-${i}`, step.key);
    }

    if (step.action !== "none") {
      if (shownAction) {
        flash(t, `sel-${i}`, step.action);
        t += 0.3;
      } else {
        t = choose(t, `sel-${i}`, "none", step.action);
        shownAction = true;
      }
    }

    if (step.pad !== null) {
      t = pickSpot(
        t,
        `chip-${i}`,
        { about: STEP_ABOUT, title: `Step ${i + 1}`, users: null },
        `pad-${step.pad}`,
        PAD_TEXT[step.pad],
      );
    }

    if (shownTimes) {
      flash(t, `t-${i}`, String(step.times));
      t += 0.5;
    } else {
      t = edit(t, `t-${i}`, String(step.times));
      shownTimes = true;
    }
  });

  stage(
    t + 0.3,
    "Set the Actions",
    "For each Action: press its Position, press Pick on screen, then click its spot on the screen. The window fades while you pick. Done also moves on to the next step.",
  );

  const usersOf = (role: ActionRole) => {
    const at = steps
      .map((step, i) => [step.action, i + 1] as const)
      .filter(([action]) => action === role)
      .map(([, number]) => number);
    const users = role === "Done" ? ["the end of every step"] : [];

    if (at.length) users.push(`step ${at.join(", ")} (on start)`);

    return users.length ? users.join(", ") : "no step";
  };

  t += 0.5;

  for (const role of ACTION_ROLES) {
    t = pickSpot(
      t,
      `ap-${role}`,
      {
        about: ACTION_ABOUT[role],
        title: `${modifier}+${ACTION_KEYS[role]}`,
        users: usersOf(role),
      },
      `act-${role}`,
      ACTION_TEXT[role],
    );
  }

  stage(
    t + 0.3,
    "Press Start Auto",
    "The window steps aside so the keys go to the app in front. Everything now goes one thing at a time.",
  );
  t = visit(t + 0.5, "start");
  events.push({ k: "markeroff", t: t - 0.15 });

  const start = t - 0.15;

  events.push({ k: "btn", label: "Cancel (ESC)", red: true, t: start });
  events.push({ k: "runstart", t: start });
  // The window steps aside, and the keys go to the app in front.
  events.push({ k: "win", t: start + 0.4, v: "off" });
  stage(
    start + 0.5,
    "Watch it work",
    `Action → ${keyboard ? "key" : "click"} → arrow-right → ${keyboard ? "key" : "click"} …, each wait 1.3, 1.6 or 1.9 s picked at random. When the Times are made: Done.`,
  );

  const rolePresses: Record<ActionRole, number> = {
    Done: 0,
    Practice: 0,
    Retry: 0,
  };
  const padClicks: Record<PadId, number> = { A: 0, B: 0, C: 0 };
  const rowPresses = steps.map(() => 0);
  let presses = 0;
  let arrows = 0;
  let actions = 0;

  const phases = new StepPhases(steps, pick, 1, (from, to, what) => {
    waits.push({ from, label: labels[what], to });
  });
  const elapsed = (at: number) => formatElapsed(at - start);

  /** The app clicks the spot of an Action. */
  const clickAction = (at: number, role: ActionRole, tone: "act" | "done") => {
    move(at, `act-${role}`, true);
    events.push({ k: "ripple", n: 1, t: at + 0.1 });
    events.push({ id: `act-${role}`, k: "hit", t: at + 0.1 });
    rolePresses[role] += 1;
    actions += 1;
    events.push({
      id: `act-${role}`,
      k: "count",
      t: at + 0.1,
      v: rolePresses[role],
    });
    events.push({ id: "a", k: "stat", t: at + 0.1, v: actions });
    events.push({
      k: "log",
      t: at + 0.1,
      text: `${elapsed(at)}  ${role} → click`,
      tone,
    });
  };

  phases.onBegin = (at) => {
    events.push({ k: "active", row: phases.index, t: at });
    events.push({ k: "made", row: phases.index, t: at, v: 0 });
  };

  // The engine begins a second after Start (the window steps aside).
  let now = start + 1;
  let stopAt: number | null = null;
  let afterLast = false;

  for (let guard = 0; guard < 400; guard += 1) {
    const what = phases.due(now);

    if (!what) {
      const next = phases.next();

      if (next === null) break;

      now = next;
      continue;
    }

    const step = steps[phases.index];

    if (what === "action") {
      // An Action is only due for a step that has one.
      if (step.action !== "none") clickAction(now, step.action, "act");
    } else if (what === "press") {
      const row = phases.index;

      rowPresses[row] += 1;
      presses += 1;

      if (keyboard && step.key !== null) {
        events.push({ id: keyId(step.key), k: "key", t: now });
        events.push({
          id: `row-${row}`,
          k: "count",
          t: now,
          v: rowPresses[row],
        });
        events.push({
          k: "log",
          t: now,
          text: `${elapsed(now)}  key ${step.key}`,
        });
      } else if (step.pad !== null) {
        const id = `pad-${step.pad}`;

        move(now, id, true);
        events.push({ k: "ripple", n: 1, t: now + 0.1 });
        events.push({ id, k: "hit", t: now + 0.1 });
        padClicks[step.pad] += 1;
        events.push({ id, k: "count", t: now + 0.1, v: padClicks[step.pad] });
        events.push({
          k: "log",
          t: now + 0.1,
          text: `${elapsed(now)}  click ${step.pad}`,
        });
      }

      events.push({ k: "made", row, t: now, v: phases.clicks + 1 });
      events.push({ id: "n", k: "stat", t: now, v: presses });
    } else if (what === "arrow") {
      arrows += 1;
      events.push({ id: "ArrowRight", k: "key", t: now });
      events.push({ id: "r", k: "stat", t: now, v: arrows });
      events.push({ k: "log", t: now, text: `${elapsed(now)}  arrow-right` });
    } else {
      const last = phases.index === steps.length - 1;

      clickAction(now, "Done", "done");
      // The next step begins at once, and `onBegin` says it is the one under way.
      phases.advance();

      if (last) afterLast = true;
    }

    // The first thing the app does in the next round: then the mouse goes to Esc.
    if (afterLast && what !== "done") stopAt = now + 0.45;

    phases.completed(what, now);

    // The next wait is 1.3 s or more, so Esc lands before it ends.
    if (stopAt !== null) break;
  }

  if (stopAt === null) {
    throw new Error(
      "The run of the tour never reached the end of the last step",
    );
  }

  stage(
    stopAt - 0.1,
    "Press ESC to stop",
    "ESC works from any app. The mouse goes to the Esc key. Start Auto begins again at the orange step, with its count from 0.",
  );

  return finish(stopRun(stopAt) + 3.2, steps);
}
