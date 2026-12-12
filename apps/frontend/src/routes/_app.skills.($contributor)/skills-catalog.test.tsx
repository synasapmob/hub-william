import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import SkillsCatalog from "./skills-catalog";

function renderSkills(
  initialUrl = "/skills/synasapmob",
  contributor: string | null = "synasapmob",
) {
  return render(
    <MemoryRouter initialEntries={[initialUrl]}>
      <SkillsCatalog contributor={contributor} />
    </MemoryRouter>,
  );
}

function cards() {
  return screen
    .getAllByRole("heading", { level: 3 })
    .map((heading) => heading.textContent);
}

describe("SkillsCatalog", () => {
  it("makes a tab of each category folder and lists every skill under All", () => {
    renderSkills();

    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "All4",
      "Devops1",
      "Frontend2",
      "Workflow1",
    ]);
    expect(screen.getByRole("tab", { name: /^All/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(cards()).toEqual([
      "CLI CONVENTIONS",
      "FRONTEND CONVENTIONS",
      "MOCK DATA",
      "LINEAR TASK SCOPE",
    ]);
    expect(
      within(screen.getByRole("list")).getAllByText("@synasapmob"),
    ).toHaveLength(4);
  });

  it("gives each contributor the tabs of their own folders", () => {
    renderSkills("/skills/oso95", "oso95");

    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "All1",
      "Video1",
    ]);
    expect(cards()).toEqual(["SCROLL-WORLD"]);
    expect(within(screen.getByRole("list")).getByText("@oso95")).toBeVisible();
  });

  it("shows only the skills of the tab that is chosen", async () => {
    const user = userEvent.setup();
    renderSkills();

    await user.click(screen.getByRole("tab", { name: /^Frontend/ }));

    expect(screen.getByRole("tab", { name: /^Frontend/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(cards()).toEqual(["FRONTEND CONVENTIONS", "MOCK DATA"]);

    await user.click(screen.getByRole("tab", { name: /^All/ }));

    expect(cards()).toHaveLength(4);
  });

  it("opens on the tab named in the address, and on All when the address names no folder", () => {
    const { unmount } = renderSkills("/skills/oso95?category=video", "oso95");

    expect(cards()).toEqual(["SCROLL-WORLD"]);
    expect(screen.getByRole("tab", { name: /^Video/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );

    unmount();
    renderSkills("/skills/synasapmob?category=nowhere");

    expect(screen.getByRole("tab", { name: /^All/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(cards()).toHaveLength(4);
  });

  it("searches across the tabs and says when nothing matches", async () => {
    const user = userEvent.setup();
    renderSkills();

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "picsum",
    );

    expect(cards()).toEqual(["MOCK DATA"]);
    expect(screen.getByRole("tab", { name: /^Frontend/ })).toHaveTextContent(
      "Frontend1",
    );

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "-nothing",
    );

    expect(screen.getByText(/No skill matches/)).toBeVisible();
  });

  it("opens a skill in a sheet with its description, its file, its zip and how to install it", async () => {
    const user = userEvent.setup();
    renderSkills("/skills/oso95?category=video", "oso95");

    await user.click(screen.getByRole("button", { name: /SCROLL-WORLD/ }));

    expect(screen.getByRole("dialog")).toBeVisible();
    expect(screen.getByRole("heading", { name: "scroll-world" })).toBeVisible();
    expect(
      within(screen.getByRole("dialog")).getByText(
        /^Build an immersive scroll-scrubbed/,
      ),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Download zip" })).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@oso95/scroll-world.zip`,
    );
    expect(
      screen.getByRole("link", {
        name: "contributors/oso95/skills/video/scroll-world/SKILL.md",
      }),
    ).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@oso95/video/scroll-world/SKILL.md`,
    );
    expect(
      screen.getByText(
        `curl -fsSL ${window.location.origin}/tools/@synasapmob/link-skills/link.sh | bash -s -- @oso95/scroll-world`,
      ),
    ).toBeVisible();
    expect(
      screen.getByText(
        "unzip ~/Downloads/scroll-world.zip -d ~/.agents/skills",
      ),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Link skills" })).toHaveAttribute(
      "href",
      "/tools/synasapmob?node=synasapmob/link-skills",
    );
  });

  it("opens the skill named in the address", () => {
    renderSkills("/skills/synasapmob?skill=mock-data");

    expect(screen.getByRole("dialog")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Mock data" })).toBeVisible();
  });

  it("offers one zip of every skill of a contributor, and none without one", () => {
    const { unmount } = renderSkills();

    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@synasapmob.zip`,
    );

    unmount();
    renderSkills("/skills", null);

    expect(screen.queryByRole("link", { name: "Download all" })).toBeNull();
    expect(cards()).toHaveLength(5);
  });

  it("says so when a contributor has no skills yet", () => {
    renderSkills("/skills/nobody", "nobody");

    expect(screen.getByText("No skills here yet.")).toBeVisible();
    expect(screen.getAllByRole("tab")).toHaveLength(1);
  });
});

describe("SkillsCatalog pictures", () => {
  const PROMPT =
    "Add a users list to the dashboard page. Use mock data for now.";

  afterEach(() => {
    vi.useRealTimers();
  });

  it("puts a picture on the card of a skill that has a video or an example session, and none on the others", () => {
    const { container } = renderSkills("/skills", null);

    // The four example sessions, as the terminal on a card; no card has a scrollbar to use.
    expect(screen.getAllByText("Claude Code")).toHaveLength(4);
    expect(container.querySelectorAll("video")).toHaveLength(1);
    expect(container.querySelector("video")).toHaveAttribute(
      "src",
      "https://github.com/user-attachments/assets/b08e641e-985b-4bd4-83ff-6750272d0c37#t=0.1",
    );
  });

  it("plays the video of a card while it is hovered and puts it back when it is not", async () => {
    const user = userEvent.setup();
    const play = vi.spyOn(HTMLMediaElement.prototype, "play");
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause");
    renderSkills("/skills", null);

    await user.hover(screen.getByRole("button", { name: /SCROLL-WORLD/ }));

    expect(play).toHaveBeenCalledOnce();

    await user.unhover(screen.getByRole("button", { name: /SCROLL-WORLD/ }));

    expect(pause).toHaveBeenCalledOnce();
  });

  it("shows the video of a skill in its sheet, with controls", () => {
    renderSkills("/skills/oso95?skill=scroll-world", "oso95");

    const video = screen.getByRole("dialog").querySelector("video");

    expect(video).toHaveAttribute(
      "src",
      "https://github.com/user-attachments/assets/b08e641e-985b-4bd4-83ff-6750272d0c37",
    );
    expect(video).toHaveAttribute("controls");
  });

  it("shows the example session of a skill in its sheet as text for a screen reader, with nothing to restart or scroll", () => {
    renderSkills("/skills/synasapmob?skill=mock-data");

    const sheet = within(screen.getByRole("dialog"));

    expect(
      sheet.getByText(/^You: Add a users list to the dashboard page/),
    ).toBeInTheDocument();
    expect(sheet.queryByRole("button", { name: /replay/i })).toBeNull();
  });

  it("plays the example session again and again while the sheet is open", () => {
    vi.useFakeTimers();
    renderSkills("/skills/synasapmob?skill=mock-data");

    // The card behind the sheet shows the same session as a still, typed in full.
    const prompt = () => within(screen.getByRole("dialog")).queryByText(PROMPT);

    expect(prompt()).toBeNull();

    let typed = false;
    let restarted = false;

    for (let step = 0; step < 400 && !restarted; step += 1) {
      act(() => {
        vi.advanceTimersByTime(100);
      });

      if (prompt()) typed = true;
      else if (typed) restarted = true;
    }

    expect(typed).toBe(true);
    expect(restarted).toBe(true);
  });
});
