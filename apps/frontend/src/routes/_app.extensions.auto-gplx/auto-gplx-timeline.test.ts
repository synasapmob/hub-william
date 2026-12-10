import { describe, expect, it } from "vitest";

import {
  buildTimeline,
  formatElapsed,
  keyId,
  SIM_TABS,
  STEP_DELAYS,
  type SimEvent,
  type SimOs,
  type SimTab,
  type Timeline,
} from "./auto-gplx-timeline";

const OSES: readonly SimOs[] = ["mac", "win"];

function eventsOf<K extends SimEvent["k"]>(timeline: Timeline, kind: K) {
  return timeline.events.filter(
    (event): event is Extract<SimEvent, { k: K }> => event.k === kind,
  );
}

function first<K extends SimEvent["k"]>(timeline: Timeline, kind: K) {
  const found = eventsOf(timeline, kind)[0];

  if (!found) throw new Error(`The tour has no ${kind} event`);

  return found;
}

/** The step tabs: the run of the Keyboard and of the Pointer tab goes by the same rules. */
const STEP_TABS: readonly SimTab[] = ["keyboard", "pointer"];

describe("formatElapsed", () => {
  it("reads minutes, seconds and tenths", () => {
    expect(formatElapsed(0)).toBe("00:00.0");
    expect(formatElapsed(5.84)).toBe("00:05.8");
    expect(formatElapsed(65.04)).toBe("01:05.0");
    expect(formatElapsed(-3)).toBe("00:00.0");
  });
});

describe("keyId", () => {
  it("names the key of the keyboard that a key of a step lights", () => {
    expect(keyId("A")).toBe("a");
    expect(keyId("a")).toBe("a");
    expect(keyId("1")).toBe("1");
    expect(keyId("ArrowRight")).toBe("ArrowRight");
  });
});

describe.each(SIM_TABS)("the tour of the %s tab", (tab) => {
  it.each(OSES)("is the same every time it is made (%s)", (os) => {
    expect(buildTimeline(tab, os)).toEqual(buildTimeline(tab, os));
  });

  it.each(OSES)("has events in order, all inside its length (%s)", (os) => {
    const timeline = buildTimeline(tab, os);
    const times = timeline.events.map((event) => event.t);

    expect(times.every(Number.isFinite)).toBe(true);
    expect([...times].sort((a, b) => a - b)).toEqual(times);
    expect(Math.min(...times)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...times)).toBeLessThan(timeline.duration);
  });

  it("has chapters in order, that the stage events point to", () => {
    const timeline = buildTimeline(tab, "mac");

    expect(timeline.chapters.length).toBeGreaterThanOrEqual(5);
    expect(timeline.chapters.map((chapter) => chapter.t)).toEqual(
      [...timeline.chapters.map((chapter) => chapter.t)].sort((a, b) => a - b),
    );
    expect(eventsOf(timeline, "stage").map((event) => event.i)).toEqual(
      timeline.chapters.map((_, index) => index),
    );
    expect(timeline.chapters.at(-1)?.title).toBe("Press ESC to stop");
  });

  it("turns the label off when Start Auto is pressed", () => {
    const timeline = buildTimeline(tab, "mac");
    const start = first(timeline, "runstart");

    expect(
      eventsOf(timeline, "markeroff").some(
        (event) => Math.abs(event.t - start.t) < 0.001,
      ),
    ).toBe(true);
    expect(
      eventsOf(timeline, "tap").some(
        (event) => event.id === "start" && Math.abs(event.t - start.t) < 0.001,
      ),
    ).toBe(true);
  });

  it("ends with the mouse on the Esc key, and the run stopped there", () => {
    const timeline = buildTimeline(tab, "mac");
    const moveToEsc = eventsOf(timeline, "cursor").find(
      (event) => event.id === "k-Esc",
    );
    const stop = first(timeline, "runstop");

    expect(moveToEsc).toBeDefined();
    expect(stop.t).toBeGreaterThan(moveToEsc?.t ?? Infinity);
    expect(
      eventsOf(timeline, "key").some(
        (event) => event.id === "Esc" && event.t === stop.t,
      ),
    ).toBe(true);
    expect(
      eventsOf(timeline, "btn").find((event) => event.t === stop.t),
    ).toMatchObject({ label: "Start Auto", red: false });
  });

  it("does nothing of the app after the mouse sets off for Esc", () => {
    const timeline = buildTimeline(tab, "mac");
    const moveToEsc = eventsOf(timeline, "cursor").find(
      (event) => event.id === "k-Esc",
    );
    const after = timeline.events.filter(
      (event) => event.t > (moveToEsc?.t ?? Infinity),
    );
    const doneByApp = ["ripple", "hit", "count", "stat", "made", "set", "pop"];

    expect(after.filter((event) => doneByApp.includes(event.k))).toEqual([]);
    // ... and the mouse moves no more but to press the key.
    expect(after.filter((event) => event.k === "cursor")).toEqual([]);
  });
});

describe("the tour of the Click tab", () => {
  const timeline = buildTimeline("click", "mac");

  it("saves a position, sets 00:00:02 and Double-Click, then runs", () => {
    expect(first(timeline, "marker")).toMatchObject({
      el: "zone",
      label: "X=640, Y=360",
    });

    const typed = eventsOf(timeline, "set").filter(
      (event) => event.id === "f-time",
    );

    expect(typed.map((event) => event.v)).toEqual([
      "0",
      "00",
      "00:",
      "00:0",
      "00:00",
      "00:00:",
      "00:00:0",
      "00:00:02",
    ]);
    expect(eventsOf(timeline, "seg").map((event) => event.v)).toEqual([
      "Timer",
      "Double",
    ]);
  });

  it("clicks twice every two seconds, and the counter says it", () => {
    const counts = eventsOf(timeline, "count").map((event) => event.v);
    const hits = eventsOf(timeline, "ripple");
    const start = first(timeline, "runstart");

    expect(counts).toEqual([2, 4, 6, 8]);
    expect(hits.map((event) => event.n)).toEqual([2, 2, 2, 2]);
    expect(hits.map((event) => +(event.t - start.t - 0.1).toFixed(2))).toEqual([
      2, 4, 6, 8,
    ]);
    expect(timeline.waits).toHaveLength(4);
  });
});

describe.each(STEP_TABS)("the run of the %s tab", (tab) => {
  const timeline = buildTimeline(tab, "mac");

  it("has steps with Times that all differ: 3, 2 and 1", () => {
    expect(timeline.steps.map((step) => step.times)).toEqual([3, 2, 1]);

    const made = [0, 1, 2].map((row) =>
      Math.max(
        ...eventsOf(timeline, "made")
          .filter((event) => event.row === row)
          .map((event) => event.v),
      ),
    );

    expect(made).toEqual([3, 2, 1]);
  });

  it("starts from the first values of the app and changes them one by one", () => {
    const sets = eventsOf(timeline, "set");
    const times = sets.filter((event) => event.id.startsWith("t-"));

    // Times 0 to 3 with the mouse, once; the others by themselves.
    expect(times.map((event) => [event.id, event.v, !!event.flash])).toEqual([
      ["t-0", "3", false],
      ["t-1", "2", true],
      ["t-2", "1", true],
    ]);

    // Each kind of box is taken by the mouse only once.
    const taken = eventsOf(timeline, "hl").map((event) => event.id);

    expect(taken.filter((id) => id.startsWith("t-"))).toEqual(["t-0"]);
    expect(taken.filter((id) => id.startsWith("key-"))).toEqual(
      tab === "keyboard" ? ["key-2"] : [],
    );
    expect(eventsOf(timeline, "dd")).toHaveLength(1);
    expect(eventsOf(timeline, "addrow")).toHaveLength(1);
  });

  it("opens the popover of every Action and picks its spot on the screen", () => {
    const pops = eventsOf(timeline, "pop");
    const actions = pops.filter((event) => event.anchor.startsWith("ap-"));

    expect(actions.map((event) => event.title)).toEqual([
      "Opt+/",
      "Opt+.",
      "Opt+,",
    ]);
    expect(actions.map((event) => event.users)).toEqual([
      "the end of every step",
      tab === "keyboard" ? "step 2 (on start)" : "step 1 (on start)",
      tab === "keyboard" ? "step 1 (on start)" : "step 3 (on start)",
    ]);

    // The window fades when a spot is picked, and comes back, once for each pick.
    const fades = eventsOf(timeline, "win").filter(
      (event) => event.v === "off",
    );

    expect(fades.length).toBe(pops.length + 1); // + the run, that steps aside too
  });

  it("makes every wait 1.3, 1.6 or 1.9 seconds, but the first of the run", () => {
    const start = first(timeline, "runstart");
    const durations = timeline.waits.map(
      (wait) => +(wait.to - wait.from).toFixed(2),
    );

    // The first wait is cut by the second the window takes to step aside.
    expect(durations[0]).toBeLessThanOrEqual(0.9);
    expect(timeline.waits[0].from).toBeCloseTo(start.t + 1, 5);
    expect(
      durations
        .slice(1)
        .every((length) =>
          STEP_DELAYS.some((d) => Math.abs(d - length) < 0.011),
        ),
    ).toBe(true);
  });

  it("runs one thing at a time: no wait overlaps another", () => {
    for (let i = 1; i < timeline.waits.length; i += 1) {
      expect(timeline.waits[i].from).toBeGreaterThanOrEqual(
        timeline.waits[i - 1].to - 1e-9,
      );
    }
  });

  it("goes round once: three Done, one for each step, in order", () => {
    const dones = eventsOf(timeline, "log").filter((event) =>
      /Done/.test(event.text),
    );
    const active = eventsOf(timeline, "active").map((event) => event.row);

    expect(dones).toHaveLength(3);
    // Rows 0, 1, 2 and then the first again, which the run stops on.
    expect(active).toEqual([0, 1, 2, 0]);
  });

  it("counts the actions, the presses and the arrows it made", () => {
    const stat = (id: "n" | "r" | "a") =>
      eventsOf(timeline, "stat")
        .filter((event) => event.id === id)
        .at(-1)?.v;

    // 3 + 2 + 1 presses, an arrow after each, 3 Done and the Action of every step but the third, twice for the first.
    expect(stat("n")).toBe(6);
    expect(stat("r")).toBe(6);
    expect(stat("a")).toBe(6);
  });

  it("stops in the first thing the app does in the next round", () => {
    const stopMove = eventsOf(timeline, "cursor").find(
      (event) => event.id === "k-Esc",
    );
    const lastClick = eventsOf(timeline, "ripple").at(-1);

    expect((stopMove?.t ?? 0) - (lastClick?.t ?? 0)).toBeGreaterThan(0.3);
    expect((stopMove?.t ?? 0) - (lastClick?.t ?? 0)).toBeLessThan(0.5);
  });
});

describe("the tour of the Keyboard tab", () => {
  const timeline = buildTimeline("keyboard", "mac");

  it("changes the key of the third step from 3 to a, and presses the keys that were set", () => {
    expect(
      eventsOf(timeline, "set").find((event) => event.id === "key-2"),
    ).toMatchObject({ v: "a" });

    const pressed = eventsOf(timeline, "key")
      .filter((event) => event.id !== "ArrowRight" && event.id !== "Esc")
      .map((event) => event.id);

    expect(pressed).toEqual(["1", "1", "1", "2", "2", "a"]);
  });

  it("counts the presses of every shortcut, one by one", () => {
    const counts = eventsOf(timeline, "count").filter((event) =>
      event.id.startsWith("row-"),
    );

    expect(counts.map((event) => [event.id, event.v])).toEqual([
      ["row-0", 1],
      ["row-0", 2],
      ["row-0", 3],
      ["row-1", 1],
      ["row-1", 2],
      ["row-2", 1],
    ]);
  });

  it("holds the key of the Mac or of Windows for the shortcuts", () => {
    expect(
      eventsOf(buildTimeline("keyboard", "win"), "pop").map((e) => e.title),
    ).toEqual(["Alt+/", "Alt+.", "Alt+,"]);
  });
});

describe("the tour of the Pointer tab", () => {
  const timeline = buildTimeline("pointer", "mac");

  it("picks each Position on the screen, one for each step", () => {
    const steps = eventsOf(timeline, "pop").filter((event) =>
      event.anchor.startsWith("chip-"),
    );

    expect(steps.map((event) => event.title)).toEqual([
      "Step 1",
      "Step 2",
      "Step 3",
    ]);
    expect(steps.every((event) => event.users === null)).toBe(true);
    expect(
      eventsOf(timeline, "marker")
        .slice(0, 3)
        .map((event) => [event.el, event.label]),
    ).toEqual([
      ["pad-A", "X=320, Y=360"],
      ["pad-B", "X=640, Y=360"],
      ["pad-C", "X=960, Y=360"],
    ]);
  });

  it("clicks the positions in order, and each counts its clicks", () => {
    const counts = eventsOf(timeline, "count").filter((event) =>
      event.id.startsWith("pad-"),
    );

    expect(counts.map((event) => [event.id, event.v])).toEqual([
      ["pad-A", 1],
      ["pad-A", 2],
      ["pad-A", 3],
      ["pad-B", 1],
      ["pad-B", 2],
      ["pad-C", 1],
    ]);
  });
});
