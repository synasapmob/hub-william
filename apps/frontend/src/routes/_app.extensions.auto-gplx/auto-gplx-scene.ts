import {
  ACTION_ROLES,
  type SimTab,
  type StepAction,
  type Timeline,
} from "./auto-gplx-timeline";

/** How long, in seconds, what a click or a key leaves behind is seen. */
export const EFFECT_SECONDS = {
  flash: 0.9,
  hit: 0.36,
  key: 0.32,
  ripple: 0.65,
  tap: 0.9,
} as const;

/** The second click of a Double-Click comes this long after the first. */
const DOUBLE_CLICK_GAP = 0.2;

/** How many lines of the log are kept (the last ones). */
const LOG_LINES = 3;

export interface Popover {
  anchor: string;
  title: string;
  about: string;
  users: string | null;
}

export interface Ripple {
  key: string;
  /** The element the mouse is on. */
  id: string;
  fx: number;
  fy: number;
  /** 0 when it begins, 1 when it is gone. */
  progress: number;
}

export interface Scene {
  /** The chapter that is playing. */
  stage: number;
  /** The window of the app is faint: it has stepped aside. */
  faded: boolean;
  /** What the boxes say, by the id of the box. */
  fields: Record<string, string>;
  /** The box whose text is taken (it was pressed). */
  highlighted: string | null;
  /** The boxes that took a value by themselves a moment ago. */
  flashing: string[];
  segments: { mode: string; type: string };
  button: { label: string; red: boolean };
  popover: Popover | null;
  dropdown: { anchor: string; cur: StepAction } | null;
  /** How many rows the list of steps has (a run begins with two; + Add makes it three). */
  rows: number;
  /** The presses or clicks each step has made so far. */
  made: number[];
  /** The step under way. */
  active: number;
  /** Counters of the screen, by the id of what counts. */
  counts: Record<string, number>;
  stats: { n: number; r: number; a: number };
  log: { text: string; tone?: "act" | "done" }[];
  /** Seconds since Start Auto, until Esc. */
  elapsed: number;
  cursor: { id: string; warp: boolean; fx: number; fy: number };
  marker: { el: string; label: string } | null;
  ripples: Ripple[];
  /** The elements pressed a moment ago. */
  tapped: string[];
  /** The elements a click or a key of the app landed on a moment ago. */
  hit: string[];
  /** The keys of the keyboard that are down. */
  lit: string[];
  /** The wait of the run that is going on. */
  wait: { label: string; remaining: number; progress: number } | null;
}

/** What the boxes of each tab say before anything is done. */
function firstFields(tab: SimTab) {
  const fields: Record<string, string> = {};

  if (tab === "click") {
    fields.save = "Save position";
    fields["f-time"] = "00:00:10";

    return fields;
  }

  for (let row = 0; row < 3; row += 1) {
    fields[`sel-${row}`] = "none";
    fields[`t-${row}`] = "0";

    if (tab === "keyboard") fields[`key-${row}`] = String(row + 1);
    else fields[`chip-${row}`] = "X=0, Y=0";
  }

  for (const role of ACTION_ROLES) fields[`ap-${role}`] = "X=0, Y=0";

  return fields;
}

/** The scene of the tour of a tab, before the first event. */
function firstScene(tab: SimTab): Scene {
  return {
    active: 0,
    button: { label: "Start Auto", red: false },
    counts: {},
    // Where the mouse waits before it goes to the first box.
    cursor: { fx: 0.82, fy: 0.66, id: "screen", warp: false },
    dropdown: null,
    elapsed: 0,
    faded: false,
    fields: firstFields(tab),
    flashing: [],
    highlighted: null,
    hit: [],
    lit: [],
    log: [],
    made: [0, 0, 0],
    marker: null,
    popover: null,
    ripples: [],
    rows: tab === "click" ? 0 : 2,
    segments: { mode: "Timer", type: "One" },
    stage: -1,
    stats: { a: 0, n: 0, r: 0 },
    tapped: [],
    wait: null,
  };
}

/**
 * What the scene is, `time` seconds into the tour. It is worked out from the
 * start every time (the events are few), so any second can be asked for in any
 * order, which is what a bar that is dragged does.
 */
export function sceneAt(timeline: Timeline, time: number): Scene {
  const scene = firstScene(timeline.tab);
  let runStart: number | null = null;
  let runStop: number | null = null;
  // What leaves a mark for a moment: when it happened, to know how long ago it was.
  const taps: { id: string; at: number }[] = [];
  const hits: { id: string; at: number }[] = [];
  const keys: { id: string; at: number }[] = [];
  const flashes: { id: string; at: number }[] = [];
  const clicks: {
    id: string;
    fx: number;
    fy: number;
    at: number;
    n: number;
  }[] = [];

  for (const event of timeline.events) {
    if (event.t > time) break;

    switch (event.k) {
      case "stage":
        scene.stage = event.i;
        break;
      case "win":
        scene.faded = event.v === "off";
        break;
      case "cursor":
        scene.cursor = {
          fx: event.fx ?? 0.5,
          fy: event.fy ?? 0.5,
          id: event.id,
          warp: !!event.warp,
        };
        break;
      case "tap":
        if (event.id) taps.push({ at: event.t, id: event.id });
        clicks.push({ ...scene.cursor, at: event.t, n: 1 });
        break;
      case "ripple":
        clicks.push({ ...scene.cursor, at: event.t, n: event.n });
        break;
      case "hit":
        hits.push({ at: event.t, id: event.id });
        break;
      case "marker":
        scene.marker = { el: event.el, label: event.label };
        break;
      case "markeroff":
        scene.marker = null;
        break;
      case "set":
        scene.fields[event.id] = event.v;

        if (scene.highlighted === event.id) scene.highlighted = null;
        if (event.flash) flashes.push({ at: event.t, id: event.id });

        break;
      case "hl":
        scene.highlighted = event.id;
        break;
      case "seg":
        scene.segments = { ...scene.segments, [event.g]: event.v };
        break;
      case "btn":
        scene.button = { label: event.label, red: event.red };
        break;
      case "pop":
        scene.popover = {
          about: event.about,
          anchor: event.anchor,
          title: event.title,
          users: event.users,
        };
        break;
      case "popclose":
        scene.popover = null;
        break;
      case "dd":
        scene.dropdown = { anchor: event.anchor, cur: event.cur };
        break;
      case "ddclose":
        scene.dropdown = null;
        break;
      case "addrow":
        scene.rows = 3;
        break;
      case "key":
        keys.push({ at: event.t, id: event.id });
        break;
      case "count":
        scene.counts[event.id] = event.v;
        break;
      case "stat":
        scene.stats[event.id] = event.v;
        break;
      case "made":
        scene.made[event.row] = event.v;
        break;
      case "active":
        scene.active = event.row;
        break;
      case "log":
        scene.log = [
          ...scene.log,
          { text: event.text, tone: event.tone },
        ].slice(-LOG_LINES);
        break;
      case "runstart":
        runStart = event.t;
        break;
      case "runstop":
        runStop = event.t;
        break;
    }
  }

  const recent = (list: { id: string; at: number }[], seconds: number) =>
    list.filter((entry) => time - entry.at < seconds).map((entry) => entry.id);

  scene.tapped = recent(taps, EFFECT_SECONDS.tap);
  scene.hit = recent(hits, EFFECT_SECONDS.hit);
  scene.lit = recent(keys, EFFECT_SECONDS.key);
  scene.flashing = recent(flashes, EFFECT_SECONDS.flash);

  for (const click of clicks) {
    for (let i = 0; i < click.n; i += 1) {
      const age = time - (click.at + i * DOUBLE_CLICK_GAP);

      if (age < 0 || age >= EFFECT_SECONDS.ripple) continue;

      scene.ripples.push({
        fx: click.fx,
        fy: click.fy,
        id: click.id,
        key: `${click.at}-${i}`,
        progress: age / EFFECT_SECONDS.ripple,
      });
    }
  }

  if (runStart !== null) {
    scene.elapsed = (runStop !== null ? runStop : time) - runStart;
  }

  // Esc ends the run, and with it the wait that was going on.
  if (runStop === null) {
    const wait = timeline.waits.find(
      (candidate) => time >= candidate.from && time < candidate.to,
    );

    if (wait) {
      scene.wait = {
        label: wait.label,
        progress: (time - wait.from) / (wait.to - wait.from),
        remaining: wait.to - time,
      };
    }
  }

  return scene;
}
