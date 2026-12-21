import { describe, expect, it } from "vitest";

import { EFFECT_SECONDS, sceneAt } from "./auto-gplx-scene";
import {
  buildTimeline,
  type SimEvent,
  type Timeline,
} from "./auto-gplx-timeline";

function eventsOf<K extends SimEvent["k"]>(timeline: Timeline, kind: K) {
  return timeline.events.filter(
    (event): event is Extract<SimEvent, { k: K }> => event.k === kind,
  );
}

function timeOf(timeline: Timeline, kind: SimEvent["k"], index = 0) {
  const event = timeline.events.filter((candidate) => candidate.k === kind)[
    index
  ];

  if (!event) throw new Error(`The tour has no ${kind} event number ${index}`);

  return event.t;
}

const EPSILON = 0.001;

describe("sceneAt", () => {
  it("gives the same scene for the same second, whatever was asked before", () => {
    const timeline = buildTimeline("pointer");
    const fresh = sceneAt(timeline, 12.3);

    sceneAt(timeline, 40);
    sceneAt(timeline, 1);

    expect(sceneAt(timeline, 12.3)).toEqual(fresh);
  });

  it("does not change the script", () => {
    const timeline = buildTimeline("pointer");
    const before = structuredClone(timeline);

    sceneAt(timeline, 30);

    expect(timeline).toEqual(before);
  });
});

describe("the scene of the Click tab", () => {
  const timeline = buildTimeline("click");

  it("begins as the app does: Timer, One-Click, 00:00:10, Save position", () => {
    const scene = sceneAt(timeline, 0);

    expect(scene.segments).toEqual({ mode: "Timer", type: "One" });
    expect(scene.fields).toMatchObject({
      "f-time": "00:00:10",
      save: "Save position",
    });
    expect(scene.button).toEqual({ label: "Start Auto", red: false });
    expect(scene.faded).toBe(false);
    expect(scene.marker).toBeNull();
  });

  it("fades the window while the spot is picked, and shows its label", () => {
    const fade = timeOf(timeline, "win", 0);
    const picked = timeOf(timeline, "marker");
    const back = timeOf(timeline, "win", 1);

    expect(sceneAt(timeline, fade + EPSILON).faded).toBe(true);
    expect(sceneAt(timeline, picked + EPSILON).marker).toEqual({
      el: "zone",
      label: "X=640, Y=360",
    });
    expect(sceneAt(timeline, back + EPSILON).faded).toBe(false);
    expect(sceneAt(timeline, back + 0.2).fields.save).toBe(
      "Position saved · X=640, Y=360",
    );
  });

  it("shows no label from the moment Start Auto is pressed", () => {
    const start = timeOf(timeline, "runstart");

    expect(sceneAt(timeline, start - 0.5).marker).not.toBeNull();
    expect(sceneAt(timeline, start + EPSILON).marker).toBeNull();
    expect(sceneAt(timeline, start + EPSILON).button).toEqual({
      label: "Cancel (ESC)",
      red: true,
    });
  });

  it("counts the clicks and the seconds of the run, and keeps them at Esc", () => {
    const start = timeOf(timeline, "runstart");
    const stop = timeOf(timeline, "runstop");
    const running = sceneAt(timeline, start + 4.5);

    expect(running.counts.zone).toBe(4);
    expect(running.stats.n).toBe(4);
    expect(running.elapsed).toBeCloseTo(4.5, 5);
    expect(running.wait?.label).toBe("next click");

    const stopped = sceneAt(timeline, stop + 1);
    const later = sceneAt(timeline, stop + 2);

    expect(stopped.counts.zone).toBe(8);
    expect(stopped.button).toEqual({ label: "Start Auto", red: false });
    expect(stopped.elapsed).toBeCloseTo(stop - start, 5);
    expect(later.elapsed).toBe(stopped.elapsed);
    expect(stopped.wait).toBeNull();
  });

  it("shows two ripples for a Double-Click, 0.2 s apart", () => {
    const click = timeOf(timeline, "ripple");

    expect(sceneAt(timeline, click + 0.05).ripples).toHaveLength(1);
    expect(sceneAt(timeline, click + 0.3).ripples).toHaveLength(2);
    expect(
      sceneAt(timeline, click + 0.2 + EFFECT_SECONDS.ripple + 0.05).ripples,
    ).toHaveLength(0);
  });
});

describe("the scene of the Pointer tab", () => {
  const timeline = buildTimeline("pointer");

  it("begins with one Times field and only Done and Practice positions", () => {
    expect(sceneAt(timeline, 0).fields).toEqual({
      "t-0": "10",
      "ap-Done": "X=0, Y=0",
      "ap-Practice": "X=0, Y=0",
    });
  });

  it("takes the text of a box when it is pressed, then types the new one", () => {
    const taken = eventsOf(timeline, "hl")[0];
    const typed = eventsOf(timeline, "set").find((e) => e.id === "t-0");

    expect(taken.id).toBe("t-0");
    expect(sceneAt(timeline, taken.t + EPSILON).highlighted).toBe("t-0");
    expect(sceneAt(timeline, taken.t + EPSILON).fields["t-0"]).toBe("10");

    const after = sceneAt(timeline, (typed?.t ?? 0) + EPSILON);

    expect(after.highlighted).toBeNull();
    expect(after.fields["t-0"]).toBe("3");
  });

  it("fades the window when a spot is picked, and again while it runs", () => {
    // The tab has the three popovers of its Actions: Done is the first.
    const pop = timeOf(timeline, "pop", 0);
    const pick = eventsOf(timeline, "popclose")[0];
    const run = timeOf(timeline, "runstart");

    expect(sceneAt(timeline, pop + EPSILON).popover?.title).toBe("Opt+/");
    expect(sceneAt(timeline, pop + EPSILON).faded).toBe(false);
    expect(sceneAt(timeline, pick.t + EPSILON).popover).toBeNull();
    expect(sceneAt(timeline, pick.t + 0.5).faded).toBe(true);
    expect(sceneAt(timeline, pick.t + 1.2).faded).toBe(false);
    expect(sceneAt(timeline, run + 1).faded).toBe(true);
  });

  it("counts the clicks of each answer and of each Action", () => {
    const stop = timeOf(timeline, "runstop");
    const scene = sceneAt(timeline, stop + 1);

    expect([1, 2, 3, 4].map((option) => scene.counts[`ans-${option}`])).toEqual(
      [undefined, undefined, 3, undefined],
    );
    expect(
      ["Done", "Practice"].map((role) => scene.counts[`act-${role}`]),
    ).toEqual([1, 2]);
    expect(scene.stats).toEqual({ a: 3, n: 3, r: 3 });
    // It is the first step again that is under way, with 0 made.
    expect(scene.active).toBe(0);
    expect(scene.made[0]).toBe(0);
  });

  it("lights the right arrow after a click, and Esc at the end, and shows the window again", () => {
    const arrow = eventsOf(timeline, "key").find(
      (event) => event.id === "ArrowRight",
    );
    const stop = timeOf(timeline, "runstop");

    expect(sceneAt(timeline, (arrow?.t ?? 0) + EPSILON).lit).toEqual([
      "ArrowRight",
    ]);
    expect(
      sceneAt(timeline, (arrow?.t ?? 0) + EFFECT_SECONDS.key + 0.05).lit,
    ).toEqual([]);
    expect(sceneAt(timeline, stop + 0.1).lit).toEqual(["Esc"]);
    expect(sceneAt(timeline, stop + 0.1).cursor.id).toBe("k-Esc");
    expect(sceneAt(timeline, stop + 1).faded).toBe(false);
    expect(sceneAt(timeline, stop + 1).button.label).toBe("Start Auto");
  });

  it("shows how long is left of the wait, and that it is all one wait at a time", () => {
    const start = timeOf(timeline, "runstart");
    const scene = sceneAt(timeline, start + 3);

    expect(scene.wait).not.toBeNull();
    expect(scene.wait?.remaining).toBeGreaterThan(0);
    expect(scene.wait?.progress).toBeGreaterThanOrEqual(0);
    expect(scene.wait?.progress).toBeLessThan(1);
  });
});
