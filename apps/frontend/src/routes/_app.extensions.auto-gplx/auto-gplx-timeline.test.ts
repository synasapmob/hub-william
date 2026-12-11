import { describe, expect, it } from "vitest";

import {
  buildTimeline,
  formatElapsed,
  SIM_TABS,
  STEP_DELAYS,
  type SimEvent,
  type Timeline,
} from "./auto-gplx-timeline";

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

describe("formatElapsed", () => {
  it("reads minutes, seconds and tenths", () => {
    expect(formatElapsed(0)).toBe("00:00.0");
    expect(formatElapsed(5.84)).toBe("00:05.8");
    expect(formatElapsed(65.04)).toBe("01:05.0");
    expect(formatElapsed(-3)).toBe("00:00.0");
  });
});

describe.each(SIM_TABS)("the tour of the %s tab", (tab) => {
  it("is the same every time it is made", () => {
    expect(buildTimeline(tab)).toEqual(buildTimeline(tab));
  });

  it("has events in order, all inside its length", () => {
    const timeline = buildTimeline(tab);
    const times = timeline.events.map((event) => event.t);

    expect(times.every(Number.isFinite)).toBe(true);
    expect([...times].sort((a, b) => a - b)).toEqual(times);
    expect(Math.min(...times)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...times)).toBeLessThan(timeline.duration);
  });

  it("turns the label off when Start Auto is pressed", () => {
    const timeline = buildTimeline(tab);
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
    const timeline = buildTimeline(tab);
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
    const timeline = buildTimeline(tab);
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
  const timeline = buildTimeline("click");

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

describe("the run of the Pointer tab", () => {
  const timeline = buildTimeline("pointer");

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

    // Each kind of box is taken by the mouse only once, and an Option is left as it is: a new step has its number.
    const taken = eventsOf(timeline, "hl").map((event) => event.id);

    expect(taken).toEqual(["t-0"]);
    expect(sets.filter((event) => event.id.startsWith("opt-"))).toEqual([]);
    expect(eventsOf(timeline, "dd")).toHaveLength(1);
    expect(eventsOf(timeline, "addrow")).toHaveLength(1);
  });

  it("opens the popover of every Action and picks its spot on the screen", () => {
    const pops = eventsOf(timeline, "pop");
    const actions = pops.filter((event) => event.anchor.startsWith("ap-"));

    // A step has no Position of its own to pick: only the Actions do.
    expect(actions).toHaveLength(pops.length);

    expect(actions.map((event) => event.title)).toEqual([
      "Opt+/",
      "Opt+.",
      "Opt+,",
    ]);
    expect(actions.map((event) => event.users)).toEqual([
      "the end of every step",
      "step 1 (on start)",
      "step 3 (on start)",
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
    // Done is clicked once for each step: its counter goes 1, 2, 3.
    const dones = eventsOf(timeline, "count")
      .filter((event) => event.id === "act-Done")
      .map((event) => event.v);
    const active = eventsOf(timeline, "active").map((event) => event.row);

    expect(dones).toEqual([1, 2, 3]);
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

describe("the tour of the Pointer tab", () => {
  const timeline = buildTimeline("pointer");

  it("gives each step its number for its Option, and clicks the answers in order", () => {
    expect(timeline.steps.map((step) => step.option)).toEqual([1, 2, 3]);

    const counts = eventsOf(timeline, "count").filter((event) =>
      event.id.startsWith("ans-"),
    );

    expect(counts.map((event) => [event.id, event.v])).toEqual([
      ["ans-1", 1],
      ["ans-1", 2],
      ["ans-1", 3],
      ["ans-2", 1],
      ["ans-2", 2],
      ["ans-3", 1],
    ]);
  });

  it("clicks each answer where it is, with the mouse warped there, and lands on it", () => {
    const clicks = eventsOf(timeline, "hit").filter((event) =>
      event.id.startsWith("ans-"),
    );

    expect(clicks.map((event) => event.id)).toEqual([
      "ans-1",
      "ans-1",
      "ans-1",
      "ans-2",
      "ans-2",
      "ans-3",
    ]);
    expect(
      eventsOf(timeline, "cursor")
        .filter((event) => event.id.startsWith("ans-"))
        .every((event) => event.warp),
    ).toBe(true);
  });

  it("presses the right arrow after every click of an answer", () => {
    const arrows = eventsOf(timeline, "key").filter(
      (event) => event.id === "ArrowRight",
    );

    expect(arrows).toHaveLength(6);
  });
});
