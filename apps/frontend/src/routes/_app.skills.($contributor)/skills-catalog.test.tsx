import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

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
      "All5",
      "Devops1",
      "Frontend2",
      "Video1",
      "Workflow1",
    ]);
    expect(screen.getByRole("tab", { name: /^All/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(cards()).toEqual([
      "OPERATOR CLI CONVENTIONS",
      "FRONTEND CONVENTIONS",
      "MOCK DATA",
      "SCROLL-WORLD",
      "LINEAR TASK SCOPE",
    ]);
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

    expect(cards()).toHaveLength(5);
  });

  it("opens on the tab named in the address, and on All when the address names no folder", () => {
    const { unmount } = renderSkills("/skills/synasapmob?category=video");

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
    expect(cards()).toHaveLength(5);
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
    renderSkills("/skills/synasapmob?category=video");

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
      `${window.location.origin}/catalog/collections/synasapmob/skills/scroll-world.zip`,
    );
    expect(
      screen.getByRole("link", {
        name: "contributors/synasapmob/skills/video/scroll-world/SKILL.md",
      }),
    ).toHaveAttribute(
      "href",
      `${window.location.origin}/catalog/contributors/synasapmob/skills/video/scroll-world/SKILL.md`,
    );
    expect(
      screen.getByText(
        "unzip ~/Downloads/scroll-world.zip -d ~/.agents/skills",
      ),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Link skills" })).toHaveAttribute(
      "href",
      "/tools/synasapmob?node=link-skills",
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
      `${window.location.origin}/catalog/collections/synasapmob/skills.zip`,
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
