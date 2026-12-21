import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AutoGplxSimulator from "./auto-gplx-simulator";
import { buildTimeline } from "./auto-gplx-timeline";

/** Plays the tour for `seconds` of the page's clock. */
function play(seconds: number) {
  act(() => {
    vi.advanceTimersByTime(seconds * 1000);
  });
}

/** What Radix does when a tab is pressed with the left button. */
function pressTab(name: RegExp) {
  act(() => {
    fireEvent.mouseDown(screen.getByRole("tab", { name }), {
      button: 0,
      ctrlKey: false,
    });
  });
}

function stubReducedMotion(reduced: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockImplementation((query: string) => ({
      addEventListener: vi.fn(),
      matches: reduced && query.includes("prefers-reduced-motion"),
      removeEventListener: vi.fn(),
    })),
  );
}

/** The second of the tour, in the Click tab, when Start Auto is pressed. */
function clickRunStart() {
  const start = buildTimeline("click").events.find(
    (event) => event.k === "runstart",
  );

  if (!start) throw new Error("The Click tour has no run");

  return start.t;
}

describe("AutoGplxSimulator", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    stubReducedMotion(false);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    // Also when a test fails before it puts back what it spied on.
    vi.restoreAllMocks();
  });

  it("has a tab for each tab of the app, the first one chosen, and no caption that says it is a simulation", () => {
    render(<AutoGplxSimulator />);

    expect(
      screen
        .getAllByRole("tab")
        .map((tab) => [tab.textContent, tab.getAttribute("aria-selected")]),
    ).toEqual([
      ["Click", "true"],
      ["Pointer", "false"],
    ]);
    expect(screen.queryByText(/Simulation|Simulated/i)).toBeNull();
    expect(screen.getByText(/0 clicks so far/)).toBeVisible();
  });

  it("has nothing but its tabs to press: it plays on its own, and for ever", () => {
    render(<AutoGplxSimulator />);

    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.queryByRole("slider")).toBeNull();
    expect(screen.queryByText(/Pause|Restart|Windows/)).toBeNull();
  });

  it("plays by itself: the clicks of the run are counted as it goes", () => {
    render(<AutoGplxSimulator />);

    play(clickRunStart() + 4.5);

    expect(screen.getByText(/4 clicks so far/)).toBeVisible();
    expect(screen.getByText("00:04.5")).toBeVisible();

    play(5);

    // Esc was pressed: the counter keeps its number, and the time stops.
    expect(screen.getByText(/8 clicks so far/)).toBeVisible();
  });

  it("begins again when it ends, and plays on", () => {
    render(<AutoGplxSimulator />);

    const { duration } = buildTimeline("click");

    // The third round of clicks lands 0.1 s after the sixth second of the run.
    play(clickRunStart() + 6.5);
    expect(screen.getByText(/6 clicks so far/)).toBeVisible();

    // It stays on its last scene for a moment, then it is the first scene again.
    play(duration - clickRunStart() - 6.5 + 1.5 + 0.3);

    expect(screen.getByText(/0 clicks so far/)).toBeVisible();

    play(clickRunStart() + 2.5);

    expect(screen.getByText(/2 clicks so far/)).toBeVisible();
  });

  it("shows the tour of the tab that is chosen, from its beginning", () => {
    render(<AutoGplxSimulator />);

    play(10);
    pressTab(/Pointer/);

    expect(screen.getByRole("tab", { name: /Pointer/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    // The automatic Pointer shows its question, answers and Times field.
    expect(screen.getByText("1- Red")).toBeVisible();
    expect(screen.getByText("4- Yellow")).toBeVisible();
    expect(screen.getByText("Times ↻")).toBeVisible();
    expect(
      screen.queryByText(/Position A|Keyboard|Option ↻|\+ Add|Retry/),
    ).toBeNull();
  });

  it.each(["click", "pointer"] as const)(
    "plays the whole tour of the %s tab without React saying anything is wrong",
    (name) => {
      const error = vi.spyOn(console, "error").mockImplementation(() => {});

      render(<AutoGplxSimulator />);

      if (name !== "click") pressTab(new RegExp(name, "i"));

      // A key that is not unique, for one, is only said on the console, and only when
      // the scene is drawn with it: so it is played in steps, each of which draws it.
      const seconds = buildTimeline(name).duration + 3;

      for (let passed = 0; passed < seconds; passed += 0.1) play(0.1);

      expect(error).not.toHaveBeenCalled();
    },
  );

  it("shows the app as a Mac has it, and nothing else", () => {
    render(<AutoGplxSimulator />);

    expect(screen.getByText("⌘ cmd")).toBeVisible();
    expect(screen.getByText("Camera")).toBeVisible();
    expect(screen.queryByText("⊞ win")).toBeNull();
  });

  it("names the row of the Click tab that holds Click and Camera, as the app does", () => {
    render(<AutoGplxSimulator />);

    const label = screen.getByText("Extensions");

    expect(label).toBeVisible();
    expect(label.parentElement).toContainElement(screen.getByText("Camera"));
  });

  it("is a picture: nothing in it takes the focus", () => {
    render(<AutoGplxSimulator />);

    const picture = document.querySelector(
      "[aria-hidden='true'].relative.grid",
    );

    expect(picture).not.toBeNull();
    expect(
      picture?.querySelectorAll("button, a, input, [tabindex]"),
    ).toHaveLength(0);
  });

  it("shows its first scene, still, to a person who prefers less motion", () => {
    stubReducedMotion(true);
    render(<AutoGplxSimulator />);

    play(30);

    expect(screen.getByText(/0 clicks so far/)).toBeVisible();
    expect(screen.getByText("00:00.0")).toBeVisible();
  });
});
