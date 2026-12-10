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
    const timeline = buildTimeline("keyboard", "mac");
    const fresh = sceneAt(timeline, 12.3);

    sceneAt(timeline, 40);
    sceneAt(timeline, 1);

    expect(sceneAt(timeline, 12.3)).toEqual(fresh);
  });

  it("does not change the script", () => {
    const timeline = buildTimeline("pointer", "win");
    const before = structuredClone(timeline);

    sceneAt(timeline, 30);

    expect(timeline).toEqual(before);
  });
});

describe("the scene of the Click tab", () => {
  const timeline = buildTimeline("click", "mac");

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
    expect(scene.stage).toBe(0);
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

describe("the scene of the Keyboard tab", () => {
  const timeline = buildTimeline("keyboard", "mac");

  it("begins with the two steps of a first run", () => {
    const scene = sceneAt(timeline, 0);

    expect(scene.rows).toBe(2);
    expect(scene.fields).toMatchObject({
      "key-0": "1",
      "key-1": "2",
      "sel-0": "none",
      "sel-1": "none",
      "t-0": "0",
      "t-1": "0",
    });
    expect(scene.fields["ap-Done"]).toBe("X=0, Y=0");
  });

  it("adds a third step, with its number for the key, at + Add", () => {
    const add = timeOf(timeline, "addrow");

    expect(sceneAt(timeline, add - EPSILON).rows).toBe(2);
    expect(sceneAt(timeline, add + EPSILON).rows).toBe(3);
    expect(sceneAt(timeline, add + EPSILON).fields["key-2"]).toBe("3");
  });

  it("takes the text of a box when it is pressed, then types the new one", () => {
    const taken = eventsOf(timeline, "hl")[0];
    const typed = eventsOf(timeline, "set").find((e) => e.id === "t-0");

    expect(taken.id).toBe("t-0");
    expect(sceneAt(timeline, taken.t + EPSILON).highlighted).toBe("t-0");
    expect(sceneAt(timeline, taken.t + EPSILON).fields["t-0"]).toBe("0");

    const after = sceneAt(timeline, (typed?.t ?? 0) + EPSILON);

    expect(after.highlighted).toBeNull();
    expect(after.fields["t-0"]).toBe("3");
  });

  it("shows the list of an Action open on the step that is set", () => {
    const open = timeOf(timeline, "dd");
    const close = timeOf(timeline, "ddclose");

    expect(sceneAt(timeline, open + EPSILON).dropdown).toEqual({
      anchor: "sel-0",
      cur: "none",
    });
    expect(sceneAt(timeline, close + EPSILON).dropdown).toBeNull();
    expect(sceneAt(timeline, close + EPSILON).fields["sel-0"]).toBe("Practice");
  });

  it("has every box at its value when Start Auto is pressed", () => {
    const start = timeOf(timeline, "runstart");
    const scene = sceneAt(timeline, start - 0.3);

    expect(scene.rows).toBe(3);
    expect(
      [0, 1, 2].map((row) => [
        scene.fields[`key-${row}`],
        scene.fields[`sel-${row}`],
        scene.fields[`t-${row}`],
      ]),
    ).toEqual([
      ["1", "Practice", "3"],
      ["2", "Retry", "2"],
      ["a", "none", "1"],
    ]);
    expect(
      ["Done", "Retry", "Practice"].map((role) => scene.fields[`ap-${role}`]),
    ).toEqual(["X=1120, Y=620", "X=640, Y=620", "X=160, Y=620"]);
    expect(scene.popover).toBeNull();
    expect(scene.marker).not.toBeNull();
  });

  it("fades the window when a spot is picked, and again while it runs", () => {
    // The Keyboard tab has the three popovers of its Actions: Done is the first.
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

  it("counts the presses of each shortcut, and lights the keys of the keyboard", () => {
    const presses = eventsOf(timeline, "key").filter((e) => e.id === "1");
    const at = presses[1].t;
    const scene = sceneAt(timeline, at + EPSILON);

    expect(scene.lit).toEqual(["1"]);
    expect(scene.counts["row-0"]).toBe(2);
    expect(scene.stats.n).toBe(2);
    expect(sceneAt(timeline, at + EFFECT_SECONDS.key + 0.05).lit).toEqual([]);
  });

  it("keeps the count of each step when the run goes on", () => {
    const stop = timeOf(timeline, "runstop");
    const scene = sceneAt(timeline, stop + 1);

    expect([0, 1, 2].map((row) => scene.counts[`row-${row}`])).toEqual([
      3, 2, 1,
    ]);
    expect(scene.stats).toEqual({ a: 6, n: 6, r: 6 });
    // It is the first step again that is under way, with 0 made.
    expect(scene.active).toBe(0);
    expect(scene.made[0]).toBe(0);
  });

  it("lights Esc at the end and shows the window again", () => {
    const stop = timeOf(timeline, "runstop");

    expect(sceneAt(timeline, stop + 0.1).lit).toEqual(["Esc"]);
    expect(sceneAt(timeline, stop + 0.1).cursor.id).toBe("k-Esc");
    expect(sceneAt(timeline, stop + 1).faded).toBe(false);
    expect(sceneAt(timeline, stop + 1).log.at(-1)?.text).toBe("ESC → stopped");
  });

  it("keeps the last three lines of the log", () => {
    const stop = timeOf(timeline, "runstop");

    expect(sceneAt(timeline, stop + 1).log).toHaveLength(3);
  });
});

describe("the scene of the Pointer tab", () => {
  const timeline = buildTimeline("pointer", "mac");

  it("begins with two steps that have no position", () => {
    const scene = sceneAt(timeline, 0);

    expect(scene.rows).toBe(2);
    expect(scene.fields["chip-0"]).toBe("X=0, Y=0");
    expect(scene.fields["chip-2"]).toBe("X=0, Y=0");
  });

  it("puts the position of a step on its chip once it is picked", () => {
    const marker = timeOf(timeline, "marker");

    expect(sceneAt(timeline, marker + EPSILON).marker).toEqual({
      el: "pad-A",
      label: "X=320, Y=360",
    });
    expect(sceneAt(timeline, marker + EPSILON).fields["chip-0"]).toBe(
      "X=0, Y=0",
    );
    expect(sceneAt(timeline, marker + 0.4).fields["chip-0"]).toBe(
      "X=320, Y=360",
    );
  });

  it("counts the clicks of each position and of each Action", () => {
    const stop = timeOf(timeline, "runstop");
    const scene = sceneAt(timeline, stop + 1);

    expect(["A", "B", "C"].map((pad) => scene.counts[`pad-${pad}`])).toEqual([
      3, 2, 1,
    ]);
    expect(
      ["Done", "Retry", "Practice"].map((role) => scene.counts[`act-${role}`]),
    ).toEqual([3, 2, 1]);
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
