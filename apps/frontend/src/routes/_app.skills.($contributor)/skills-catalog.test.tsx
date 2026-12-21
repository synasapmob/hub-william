import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, type NavigateOptions, type To } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import createQueryClient from "@/utils/utils.query-client";

import SkillsCatalog from "./skills-catalog";

const navigations = vi.hoisted(
  () => [] as { to: To; options?: NavigateOptions }[],
);

// The real navigation, with a note of how it was asked for.
vi.mock("react-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router")>();

  return {
    ...actual,
    useNavigate: () => {
      const navigate = actual.useNavigate();

      return (to: To, options?: NavigateOptions) => {
        navigations.push({ to, options });

        return navigate(to, options);
      };
    },
  };
});

function renderSkills(
  initialUrl = "/skills/synasapmob",
  contributor: string | null = "synasapmob",
) {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[initialUrl]}>
        <SkillsCatalog contributor={contributor} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** Ten cards are shown at a time, so reading the whole list is many renders. */
const READ_ALL = { timeout: 30_000 };

const categoryTrigger = () => screen.getByRole("button", { name: /^Category/ });

/** What the popover of categories offers, as it reads: each name with its count. */
async function categoryOptions(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: /^Category/ }));

  return within(screen.getByRole("dialog"))
    .getAllByRole("button")
    .map((option) => option.textContent);
}

async function chooseCategory(
  user: ReturnType<typeof userEvent.setup>,
  name: RegExp,
) {
  await user.click(await screen.findByRole("button", { name: /^Category/ }));
  await user.click(
    within(screen.getByRole("dialog")).getByRole("button", { name }),
  );
}

function cards() {
  return screen
    .getAllByRole("heading", { level: 3 })
    .map((heading) => heading.textContent);
}

type Report = (entries: Partial<IntersectionObserverEntry>[]) => void;

interface Watch {
  target: Element;
  report: Report;
}

let watching: Watch[] = [];

/**
 * jsdom has no IntersectionObserver. This one reports at once that whatever is
 * observed is on the screen, as it would be on one tall enough for the whole
 * page, or that it is not, as on one that never scrolls.
 */
function stubScreen(onScreen: boolean) {
  watching = [];
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      report: Report;
      target?: Element;

      constructor(report: Report) {
        this.report = report;
      }

      observe(target: Element) {
        this.target = target;
        watching.push({ target, report: this.report });
        this.report([{ isIntersecting: onScreen, target }]);
      }

      unobserve() {}

      disconnect() {
        watching = watching.filter((watch) => watch.target !== this.target);
      }
    },
  );
}

/** Moves an element onto the screen, or off it, as scrolling would. */
function moveOnScreen(target: Element, onScreen: boolean) {
  act(() => {
    for (const watch of watching.filter((item) => item.target === target)) {
      watch.report([{ isIntersecting: onScreen, target }]);
    }
  });
}

beforeEach(() => {
  stubScreen(true);
});

afterEach(() => {
  // Before the stubs go: a page that is still there would read the library, and
  // show its cards, when they are gone.
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("SkillsCatalog", () => {
  it("offers each category folder in a popover and lists every skill under All", async () => {
    const user = userEvent.setup();
    renderSkills();

    expect(categoryTrigger()).toHaveTextContent("All");
    expect(await categoryOptions(user)).toEqual([
      "All4",
      "Devops1",
      "Frontend2",
      "Workflow1",
    ]);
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

  it("offers no choice of category, and no All, to a contributor with one skill", () => {
    renderSkills("/skills/oso95", "oso95");

    expect(screen.queryByRole("button", { name: /^Category/ })).toBeNull();
    expect(cards()).toEqual(["SCROLL-WORLD"]);
    expect(within(screen.getByRole("list")).getByText("@oso95")).toBeVisible();
  });

  it("shows only the skills of the category that is chosen", async () => {
    const user = userEvent.setup();
    renderSkills();

    await chooseCategory(user, /^Frontend/);

    expect(categoryTrigger()).toHaveTextContent("Frontend");
    expect(cards()).toEqual(["FRONTEND CONVENTIONS", "MOCK DATA"]);

    await chooseCategory(user, /^All/);

    expect(categoryTrigger()).toHaveTextContent("All");
    expect(cards()).toHaveLength(4);
  });

  it("opens on the category named in the address, and on All when the address names no folder", () => {
    const { unmount } = renderSkills("/skills/synasapmob?category=frontend");

    expect(cards()).toEqual(["FRONTEND CONVENTIONS", "MOCK DATA"]);
    expect(categoryTrigger()).toHaveTextContent("Frontend");

    unmount();
    renderSkills("/skills/synasapmob?category=nowhere");

    expect(categoryTrigger()).toHaveTextContent("All");
    expect(cards()).toHaveLength(4);
  });

  it("searches across the categories and says when nothing matches", async () => {
    const user = userEvent.setup();
    renderSkills();

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "picsum",
    );

    expect(cards()).toEqual(["MOCK DATA"]);
    expect(await categoryOptions(user)).toContain("Frontend1");
    await user.keyboard("{Escape}");

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "-nothing",
    );

    expect(screen.getByText(/No skill matches/)).toBeVisible();
  });

  it("does not scroll the page back to the top when a sheet opens or closes", async () => {
    navigations.length = 0;
    const user = userEvent.setup();
    renderSkills();

    await user.click(screen.getByRole("button", { name: /MOCK DATA/ }));
    await user.keyboard("{Escape}");

    expect(navigations).toHaveLength(2);
    expect(
      navigations.every(({ options }) => options?.preventScrollReset === true),
    ).toBe(true);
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

  it("offers one zip of every skill of a contributor, and none without one", async () => {
    const { unmount } = renderSkills();

    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@synasapmob.zip`,
    );

    unmount();
    renderSkills("/skills", null);

    expect(screen.queryByRole("link", { name: "Download all" })).toBeNull();
    // Six skills, and the 124 + 108 + 15 shots that stand for video-shotcraft, video-talkcraft and mg-styles-15.
    await waitFor(() => expect(cards()).toHaveLength(6 + 247), READ_ALL);
  }, 45_000);

  it("says so when a contributor has no skills yet", () => {
    renderSkills("/skills/nobody", "nobody");

    expect(screen.getByText("No skills here yet.")).toBeVisible();
    expect(screen.queryByRole("button", { name: /^Category/ })).toBeNull();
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
    // The videos of the shots are not the videos of a skill.
    const videos = container.querySelectorAll(
      'video:not([src*="vincentwei1021.github.io"])',
    );

    expect([...videos].map((video) => video.getAttribute("src"))).toEqual([
      "https://github.com/user-attachments/assets/e2771c68-a28c-4459-ac5a-a5b685181eeb",
      "https://github.com/user-attachments/assets/b08e641e-985b-4bd4-83ff-6750272d0c37",
    ]);
  });

  it("keeps the video of a card stopped by default, muted and ready to loop", () => {
    const { container } = renderSkills("/skills", null);
    const video = container.querySelector(
      'video:not([src*="vincentwei1021.github.io"])',
    );

    expect(video).not.toHaveAttribute("autoplay");
    expect(video).toHaveProperty("muted", true);
    expect(video).toHaveAttribute("loop");
  });

  it("shows play and playback progress over a card video", () => {
    const { container } = renderSkills("/skills", null);
    const video = container.querySelector("video")!;
    const media = video.parentElement!;
    const card = media.closest("button")!;
    const progress = media.querySelector("circle[stroke-dasharray]")!;
    const circumference = Number(progress.getAttribute("stroke-dasharray"));

    expect(media.querySelector("svg.lucide-play")).toBeInTheDocument();
    expect(Number(progress.getAttribute("stroke-dashoffset"))).toBeCloseTo(
      circumference,
    );

    fireEvent.mouseEnter(card.querySelector("h3")!);
    Object.defineProperties(video, {
      currentTime: { configurable: true, value: 5, writable: true },
      duration: { configurable: true, value: 10 },
    });
    fireEvent.timeUpdate(video);

    expect(media.querySelector("svg.lucide-audio-lines")).toBeInTheDocument();
    expect(Number(progress.getAttribute("stroke-dashoffset"))).toBeCloseTo(
      circumference / 2,
    );

    fireEvent.mouseLeave(card);

    expect(media.querySelector("svg.lucide-play")).toBeInTheDocument();
    expect(Number(progress.getAttribute("stroke-dashoffset"))).toBeCloseTo(
      circumference,
    );
  });

  it("shows the video of a skill in its sheet, with controls", () => {
    renderSkills("/skills/oso95?skill=scroll-world", "oso95");

    const video = screen.getByRole("dialog").querySelector("video");

    expect(video).toHaveAttribute(
      "src",
      "https://github.com/user-attachments/assets/b08e641e-985b-4bd4-83ff-6750272d0c37",
    );
    expect(video).toHaveAttribute("controls");
    expect(video).toHaveAttribute("autoplay");
    expect(video).toHaveProperty("muted", true);
  });

  it("keeps a skeleton in the place of a video until its first frame is there, and drops it when the clip fails", () => {
    renderSkills("/skills/oso95?skill=scroll-world", "oso95");

    const sheet = within(screen.getByRole("dialog"));
    const video = screen.getByRole("dialog").querySelector("video");

    expect(sheet.getByRole("status", { name: "Loading video" })).toBeVisible();
    expect(video).toHaveClass("opacity-0");

    fireEvent.loadedData(video!);

    expect(sheet.queryByRole("status", { name: "Loading video" })).toBeNull();
    expect(video).not.toHaveClass("opacity-0");
  });

  it("drops the skeleton of a video that fails to load", () => {
    renderSkills("/skills/oso95?skill=scroll-world", "oso95");

    const sheet = within(screen.getByRole("dialog"));

    fireEvent.error(screen.getByRole("dialog").querySelector("video")!);

    expect(sheet.queryByRole("status", { name: "Loading video" })).toBeNull();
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

    // The card behind the sheet plays the same session, so look in the sheet only.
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

describe("SkillsCatalog of the owner of a library of shots", () => {
  it("offers a choice of the skills of an owner whose skills are all in one folder, and the shots of a library under its own", async () => {
    const user = userEvent.setup();
    renderSkills("/skills/vincentwei1021", "vincentwei1021");

    // One skill of their own and the shots, 124 + 108 + 15, that stand for the other three.
    await waitFor(() => expect(cards()).toHaveLength(1 + 247), READ_ALL);
    expect(await categoryOptions(user)).toEqual([
      "All248",
      "anything2-explainer1",
      "mg-styles-1515",
      "video-shotcraft124",
      "video-talkcraft108",
    ]);
    await user.keyboard("{Escape}");
    expect(cards()).toContain("AUTOLAYOUT-GAP-DIAL");
    // The card of the library skill is not listed; its shots are.
    expect(cards().some((card) => /VIDEO-SHOTCRAFT/i.test(card ?? ""))).toBe(
      false,
    );
    expect(screen.queryByRole("button", { name: "Install skill" })).toBeNull();

    await chooseCategory(user, /^video-shotcraft/);

    expect(categoryTrigger()).toHaveTextContent("video-shotcraft");
    await waitFor(() => expect(cards()).toHaveLength(124), READ_ALL);

    await chooseCategory(user, /^video-talkcraft/);

    await waitFor(() => expect(cards()).toHaveLength(108), READ_ALL);
    expect(cards()).toContain("HAND-DRAWN-ELLIPSE");

    await chooseCategory(user, /^mg-styles-15/);

    await waitFor(() => expect(cards()).toHaveLength(15), READ_ALL);
    expect(cards()).toContain("05-CEL-BOIL");

    await chooseCategory(user, /^anything2-explainer/);

    await waitFor(() => expect(cards()).toHaveLength(1), READ_ALL);
    // Their skills are folders here like any other, so their zip is offered.
    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@vincentwei1021.zip`,
    );
  }, 45_000);

  it("opens the skill of a library on its own sheet, where it is installed as any skill is", () => {
    renderSkills(
      "/skills/vincentwei1021?skill=vincentwei1021/video-shotcraft",
      "vincentwei1021",
    );

    const sheet = within(screen.getByRole("dialog"));

    expect(sheet.getByText("SKILL.md")).toBeVisible();
    expect(sheet.getByRole("link", { name: "Download zip" })).toHaveAttribute(
      "href",
      `${window.location.origin}/skills/@vincentwei1021/video-shotcraft.zip`,
    );
    expect(
      sheet.getByText(/bash -s -- @vincentwei1021\/video-shotcraft$/),
    ).toBeVisible();
  });

  it("lists them among the contributors", async () => {
    const user = userEvent.setup();
    renderSkills("/skills/oso95", "oso95");

    await user.click(screen.getByRole("button", { name: /^Catalogue/ }));

    expect(
      within(screen.getByRole("dialog")).getByRole("link", {
        name: /vincentwei1021/,
      }),
    ).toHaveAttribute("href", "/skills/vincentwei1021");
  });

  it("lists the shots as cards among the skills on the page of everyone, in place of the skill they belong to", async () => {
    const user = userEvent.setup();
    renderSkills("/skills", null);

    await waitFor(() => expect(cards()).toHaveLength(6 + 247), READ_ALL);
    expect(cards()).toContain("SCROLL-WORLD");
    expect(cards()).toContain("AUTOLAYOUT-GAP-DIAL");
    expect(cards().some((card) => /VIDEO-SHOTCRAFT/i.test(card ?? ""))).toBe(
      false,
    );
    // A shot is a card of the same list, owned by whoever owns its skill, beside the skill of the same owner.
    expect(
      within(screen.getByRole("list")).getAllByText("@vincentwei1021"),
    ).toHaveLength(1 + 247);

    // The shots are filed under the category of their skill, `video`, with the skills of everyone else in it.
    expect(await categoryOptions(user)).toContain("Video249");
    await user.keyboard("{Escape}");
    await chooseCategory(user, /^Video/);

    expect(cards()).toHaveLength(249);

    await chooseCategory(user, /^Devops/);

    expect(cards()).toEqual(["CLI CONVENTIONS"]);
  }, 45_000);

  it("shows ten cards at first, and asks for the clips and sessions of none that is not on the screen", async () => {
    stubScreen(false);
    const { container } = renderSkills("/skills", null);

    await waitFor(() => expect(cards()).toHaveLength(10));
    expect(container.querySelectorAll("video")).toHaveLength(0);
    expect(screen.queryByText("Claude Code")).toBeNull();
  });

  it("plays a clip only while hovered and on screen", () => {
    const play = vi
      .spyOn(HTMLMediaElement.prototype, "play")
      .mockResolvedValue();
    const pause = vi
      .spyOn(HTMLMediaElement.prototype, "pause")
      .mockImplementation(() => {});
    const { container } = renderSkills("/skills/oso95", "oso95");
    const media = container.querySelector("video")?.parentElement;
    const card = media?.closest("button");

    expect(play).not.toHaveBeenCalled();

    fireEvent.mouseEnter(card!);

    expect(play).toHaveBeenCalledOnce();

    play.mockClear();
    pause.mockClear();
    moveOnScreen(media!, false);

    expect(pause).toHaveBeenCalledOnce();
    expect(play).not.toHaveBeenCalled();

    moveOnScreen(media!, true);

    expect(play).toHaveBeenCalledOnce();

    fireEvent.mouseLeave(card!);

    expect(pause).toHaveBeenCalled();
  });

  it("shows ten more cards each time the end of the list is near, until there are no more", async () => {
    renderSkills("/skills", null);

    // The test screen reaches the end of every ten, so it reads the whole list.
    await waitFor(() => expect(cards()).toHaveLength(6 + 247), READ_ALL);
  }, 45_000);

  it("opens the shot of the second library when two libraries have a shot of the one name", async () => {
    renderSkills(
      "/skills/vincentwei1021?reference=video-talkcraft/flying-words",
      "vincentwei1021",
    );

    const sheet = within(await screen.findByRole("dialog"));

    expect(sheet.getByText("flying-words")).toBeVisible();
    expect(
      sheet.getByText(/bash -s -- @vincentwei1021\/video-talkcraft$/),
    ).toBeVisible();
    expect(
      sheet.getByText(
        new RegExp(
          `^Read ${window.location.origin}/skills/@vincentwei1021/video/video-talkcraft/references/cards/flying-words.md`,
        ),
      ),
    ).toBeVisible();
  });

  it("opens the shot named in the address, with what it is for and prompts that name it", async () => {
    renderSkills(
      "/skills/vincentwei1021?reference=autolayout-gap-dial.md",
      "vincentwei1021",
    );

    const dialog = await screen.findByRole("dialog");
    const sheet = within(dialog);
    const video = dialog.querySelector("video");

    expect(sheet.getByText("autolayout-gap-dial")).toBeVisible();
    expect(video).toHaveAttribute("autoplay");
    expect(video).toHaveProperty("muted", true);
    // What it is for is what the library says of it: the sheet is an introduction, and the recipe is a file.
    expect(sheet.getByText("Introduction")).toBeVisible();
    expect(sheet.getByText(/^间距拨盘驱动布局/)).toBeVisible();
    expect(sheet.queryByText("意图")).toBeNull();
    // The skill is installed as any skill is.
    expect(sheet.getByText("How to install")).toBeVisible();
    expect(
      sheet.getByText(/bash -s -- @vincentwei1021\/video-shotcraft$/),
    ).toBeVisible();
    expect(
      sheet.getByText(
        /^Use the video-shotcraft skill and build the video of my product on the shot autolayout-gap-dial\./,
      ),
    ).toBeVisible();
    // An agent without the skill reads the recipe where the site publishes it.
    expect(
      sheet.getByText(
        `Read ${window.location.origin}/skills/@vincentwei1021/video/video-shotcraft/references/shots/interaction/autolayout-gap-dial.md and build the video of my product on that shot.`,
      ),
    ).toBeVisible();
  });
});
