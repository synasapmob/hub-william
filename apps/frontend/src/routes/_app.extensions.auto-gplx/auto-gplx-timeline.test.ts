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

describe("the automatic Pointer round", () => {
  const timeline = buildTimeline("pointer");

  it("edits only Times and captures Done and Practice", () => {
    expect(eventsOf(timeline, "hl").map((event) => event.id)).toEqual(["t-0"]);
    expect(
      eventsOf(timeline, "pop").map((event) => [event.title, event.users]),
    ).toEqual([
      ["Opt+/", "the end of every round"],
      ["Opt+,", "the start of every round"],
    ]);
  });

  it("clicks the known answer three times, then Done and Practice again", () => {
    const start = first(timeline, "runstart").t;
    expect(
      eventsOf(timeline, "hit")
        .filter((event) => event.t > start)
        .map((event) => event.id),
    ).toEqual([
      "act-Practice",
      "ans-3",
      "ans-3",
      "ans-3",
      "act-Done",
      "act-Practice",
    ]);
    expect(
      eventsOf(timeline, "key").filter((event) => event.id === "ArrowRight"),
    ).toHaveLength(3);
  });

  it("keeps the app delays and never overlaps waits", () => {
    expect(timeline.waits[0].to - timeline.waits[0].from).toBeLessThanOrEqual(
      0.9,
    );

    for (let i = 1; i < timeline.waits.length; i += 1) {
      const wait = timeline.waits[i];
      expect(wait.from).toBeGreaterThanOrEqual(timeline.waits[i - 1].to - 1e-9);
      expect(
        STEP_DELAYS.some(
          (delay) => Math.abs(delay - (wait.to - wait.from)) < 0.011,
        ),
      ).toBe(true);
    }
  });
});
