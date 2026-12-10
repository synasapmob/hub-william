import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AutoGplxSimulator from "./auto-gplx-simulator";
import { buildTimeline, type SimOs, type SimTab } from "./auto-gplx-timeline";

/** Plays the tour for `seconds` of the page's clock. */
function play(seconds: number) {
  act(() => {
    vi.advanceTimersByTime(seconds * 1000);
  });
}

function setup(tab: SimTab = "click", os: SimOs = "mac") {
  const onOsChange = vi.fn();
  const view = render(
    <AutoGplxSimulator os={os} tab={tab} onOsChange={onOsChange} />,
  );

  return { ...view, onOsChange };
}

const slider = () =>
  screen.getByRole("slider", { name: "Position in the tour" });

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

describe("AutoGplxSimulator", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    stubReducedMotion(false);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("begins at the first chapter of the tab, playing, and says it is a simulation", () => {
    setup("click");

    expect(screen.getByText("Simulation · loops")).toBeVisible();
    // The header is written in lower case and shown capitalised.
    expect(screen.getByText("click tab")).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Pause the tour" }),
    ).toBeVisible();
    expect(screen.getByText(/Press Save position, then click/)).toBeVisible();
    expect(slider()).toHaveAttribute("aria-valuetext", "0:00 of 0:21");
    expect(
      screen.getByRole("button", { name: /Save position/ }),
    ).toHaveAttribute("aria-current", "step");
  });

  it("goes on by itself, and a pause holds it where it is", () => {
    setup("click");

    play(5);

    expect(slider()).toHaveAttribute("aria-valuetext", "0:05 of 0:21");

    act(() => screen.getByRole("button", { name: "Pause the tour" }).click());

    const held = slider().getAttribute("aria-valuetext");

    play(5);

    expect(slider()).toHaveAttribute("aria-valuetext", held);
    expect(screen.getByRole("button", { name: "Play the tour" })).toBeVisible();

    act(() => screen.getByRole("button", { name: "Play the tour" }).click());
    play(2);

    expect(slider().getAttribute("aria-valuetext")).not.toBe(held);
  });

  it("goes to the chapter that is pressed, and plays from there", async () => {
    vi.useRealTimers();
    vi.useFakeTimers({ shouldAdvanceTime: true });

    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });

    setup("click");

    await user.click(screen.getByRole("button", { name: /Press ESC to stop/ }));

    expect(
      screen.getByRole("button", { name: /Press ESC to stop/ }),
    ).toHaveAttribute("aria-current", "step");
    expect(screen.getByText(/ESC works from any app/)).toBeVisible();
    // The run is on, and the button of the window says how to stop it.
    expect(screen.getByText("Cancel (ESC)")).toBeVisible();
    expect(
      screen.getByRole("button", { name: /Start Auto/ }),
    ).not.toHaveAttribute("aria-current");
  });

  it("goes to the second of the bar that is dragged", () => {
    setup("keyboard");

    fireEvent.change(slider(), { target: { value: "1000" } });

    const { duration } = buildTimeline("keyboard", "mac");
    const minutes = `${Math.floor(duration / 60)}:${String(Math.round(duration) % 60).padStart(2, "0")}`;

    expect(slider()).toHaveAttribute(
      "aria-valuetext",
      `${minutes} of ${minutes}`,
    );
    // At the end the run is stopped: Esc is down and the window is back.
    expect(screen.getByText("ESC → stopped")).toBeVisible();
  });

  it("begins again at the end, after a moment, and goes on playing", () => {
    setup("click");

    fireEvent.change(slider(), { target: { value: "1000" } });
    play(0.5);

    // It stays on its last scene for 1.5 s ...
    expect(slider()).toHaveAttribute("aria-valuetext", "0:21 of 0:21");

    // ... and then begins again, and goes on.
    play(1.2);

    expect(slider()).toHaveAttribute("aria-valuetext", "0:00 of 0:21");
    expect(
      screen.getByRole("button", { name: "Pause the tour" }),
    ).toBeVisible();
  });

  it("begins the tour again from its restart button", () => {
    setup("click");

    play(8);
    act(() => screen.getByRole("button", { name: "Pause the tour" }).click());
    act(() =>
      screen.getByRole("button", { name: "Begin the tour again" }).click(),
    );

    expect(slider()).toHaveAttribute("aria-valuetext", "0:00 of 0:21");
    expect(
      screen.getByRole("button", { name: "Pause the tour" }),
    ).toBeVisible();
  });

  it("is paused for a person who prefers less motion", () => {
    stubReducedMotion(true);
    setup("click");

    play(5);

    expect(slider()).toHaveAttribute("aria-valuetext", "0:00 of 0:21");
    expect(screen.getByRole("button", { name: "Play the tour" })).toBeVisible();
  });

  it("asks for the other system, and shows the keys and the extensions of the one it is given", () => {
    const { onOsChange, rerender } = setup("click", "mac");

    expect(screen.getByRole("button", { name: "macOS" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText("⌘ cmd")).toBeVisible();
    expect(screen.getByText("Camera")).toBeVisible();

    act(() => screen.getByRole("button", { name: "Windows" }).click());

    expect(onOsChange).toHaveBeenCalledWith("win");

    rerender(
      <AutoGplxSimulator os="win" tab="click" onOsChange={onOsChange} />,
    );

    expect(screen.getByRole("button", { name: "Windows" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByText("⊞ win")).toBeVisible();
    // The camera is looked at on the Mac only.
    expect(screen.queryByText("Camera")).toBeNull();
  });

  it("keeps its place when the system changes", () => {
    const { onOsChange, rerender } = setup("click", "mac");

    play(6);
    rerender(
      <AutoGplxSimulator os="win" tab="click" onOsChange={onOsChange} />,
    );

    expect(slider()).toHaveAttribute("aria-valuetext", "0:06 of 0:21");
  });

  it("shows the shortcut of each step with the times its key was pressed, under the name it was given", () => {
    setup("keyboard");

    // The first scene: two steps, and the third is not there before + Add.
    const timeline = buildTimeline("keyboard", "mac");
    const run = timeline.chapters.find(
      (chapter) => chapter.title === "Watch it work",
    );

    fireEvent.change(slider(), {
      target: {
        value: String(
          Math.round((((run?.t ?? 0) + 14) / timeline.duration) * 1000),
        ),
      },
    });

    // The badges carry the keys as they were set: 1, 2 and a (not A: the key was typed in lower case).
    expect(screen.getByText("a", { selector: "span" })).toBeVisible();
    expect(screen.getAllByText("1").length).toBeGreaterThan(0);
    expect(screen.getByText("Key presses")).toBeVisible();
  });

  it("shows no control the tour can be driven by but its own", () => {
    setup("pointer");

    // The scene is a picture: nothing in it takes the focus or reads out.
    const picture = document.querySelector(
      "[aria-hidden='true'].relative.grid",
    );

    expect(picture).not.toBeNull();
    expect(
      picture?.querySelectorAll("button, a, input, [tabindex]"),
    ).toHaveLength(0);
  });
});
