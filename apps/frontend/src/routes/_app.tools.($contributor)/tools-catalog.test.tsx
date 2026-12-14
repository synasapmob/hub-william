import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  MemoryRouter,
  useLocation,
  type NavigateOptions,
  type To,
} from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import ToolsCatalog from "./tools-catalog";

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

function renderTools(initialUrl = "/tools", contributor: string | null = null) {
  return render(
    <MemoryRouter initialEntries={[initialUrl]}>
      <ToolsCatalog contributor={contributor} />
    </MemoryRouter>,
  );
}

function Where() {
  const { search } = useLocation();

  return <output data-testid="where">{search}</output>;
}

describe("ToolsCatalog", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    Reflect.deleteProperty(URL, "createObjectURL");
    Reflect.deleteProperty(URL, "revokeObjectURL");
  });

  it("renders one flat node per functional collection of default", () => {
    renderTools("/tools/default", "default");

    for (const name of ["GATEWAY", "JOB CRAWLER"]) {
      expect(
        screen.getByRole("button", { name: new RegExp(name) }),
      ).toBeVisible();
    }

    expect(
      screen.queryByRole("button", {
        name: /DOCUMENTS|MCP|LIBRARIES|HARNESS|OPENCODE|OMP|DOWNLOAD REEL|TEXT TO AUDIO|AUDIO TO TEXT/,
      }),
    ).toBeNull();
    expect(
      within(screen.getByRole("list")).getAllByText("@default"),
    ).toHaveLength(2);
  });

  it("lists the tools of every contributor under All Contributors, each marked with its owner", () => {
    renderTools();

    for (const name of ["GATEWAY", "JOB CRAWLER", "DOWNLOAD REEL", "MEMORY"]) {
      expect(
        screen.getByRole("button", { name: new RegExp(name) }),
      ).toBeVisible();
    }

    expect(screen.getAllByText("@default")).toHaveLength(2);
    expect(screen.getAllByText("@synasapmob").length).toBeGreaterThan(0);
  });

  it("opens a tool by its owner and id, and none when the owner is not its owner", () => {
    const { unmount } = renderTools("/tools?node=synasapmob/link-skills");

    expect(screen.getByRole("dialog")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Link skills" })).toBeVisible();

    unmount();
    renderTools("/tools?node=default/link-skills");

    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("writes the owner and the id into the address when a card is opened, and takes both out when it is closed", async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={["/tools"]}>
        <ToolsCatalog />

        <Where />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: /LINK SKILLS/ }));

    await waitFor(() =>
      expect(screen.getByTestId("where")).toHaveTextContent(
        "?node=synasapmob/link-skills",
      ),
    );
    expect(await screen.findByRole("dialog")).toBeVisible();

    await user.keyboard("{Escape}");

    await waitFor(() =>
      expect(screen.getByTestId("where")).toBeEmptyDOMElement(),
    );
  });

  it("does not scroll the page back to the top when a sheet opens or closes", async () => {
    navigations.length = 0;
    const user = userEvent.setup();
    renderTools();

    await user.click(screen.getByRole("button", { name: /LINK SKILLS/ }));
    await user.keyboard("{Escape}");

    expect(navigations).toHaveLength(2);
    expect(
      navigations.every(({ options }) => options?.preventScrollReset === true),
    ).toBe(true);
  });

  it("opens one collection sheet with its files and archive", async () => {
    const user = userEvent.setup();
    renderTools();

    await user.click(screen.getByRole("button", { name: /GATEWAY/ }));

    expect(screen.getByRole("dialog")).toBeVisible();
    expect(screen.getByRole("heading", { name: "Gateway" })).toBeVisible();
    const downloadAll = screen.getByRole("link", { name: "Download all" });
    const filesHeading = screen.getByRole("heading", { name: /files \(/i });

    expect(downloadAll).toHaveAttribute("download", "gateway.zip");
    expect(downloadAll.closest('[data-slot="sheet-header"]')).toBeNull();
    expect(downloadAll.closest("section")).toContainElement(filesHeading);

    const sourceLink = screen.getByRole("link", {
      name: "contributors/default/tools/gateway/gateway.md",
    });

    expect(sourceLink).toHaveAttribute(
      "href",
      `${window.location.origin}/tools/@default/gateway/gateway.md`,
    );
    expect(sourceLink).toHaveAttribute("target", "_blank");
    expect(sourceLink).toHaveAttribute("rel", "noreferrer");
  });

  it("saves a file only from the download text beside its path", async () => {
    const user = userEvent.setup();
    const createObjectURL = vi.fn(() => "blob:gateway-md");
    const clicked: HTMLAnchorElement[] = [];

    Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked.push(this);
    });
    renderTools();

    await user.click(screen.getByRole("button", { name: /GATEWAY/ }));
    await user.click(
      screen.getByRole("link", {
        name: "contributors/default/tools/gateway/gateway.md",
      }),
    );

    expect(createObjectURL).not.toHaveBeenCalled();

    await user.click(
      screen.getByRole("button", { name: "(click here to download)" }),
    );

    expect(createObjectURL).toHaveBeenCalledOnce();
    expect(clicked.at(-1)).toHaveAttribute("download", "gateway.md");
    expect(clicked.at(-1)).toHaveAttribute("href", "blob:gateway-md");
  });

  it("searches the files inside a collection without rendering file nodes", async () => {
    const user = userEvent.setup();
    renderTools();

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "gateway.md",
    );

    expect(screen.getByRole("button", { name: /GATEWAY/ })).toBeVisible();
    expect(screen.queryByRole("button", { name: /DOWNLOAD REEL/ })).toBeNull();
  });

  it("defaults Manual config to Codex and switches clients through a popover on the gateway tool sheet", async () => {
    const user = userEvent.setup();
    renderTools("/tools?node=gateway");

    expect(screen.getByRole("heading", { name: "Gateway" })).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "How to install and use" }),
    ).toBeVisible();
    expect(screen.getAllByText(/gateway\.sh \| bash/)).toHaveLength(1);
    expect(
      screen.getByText(/gateway\.sh \| bash -s -- 'YOUR_GATEWAY_KEY'/),
    ).toBeVisible();
    expect(
      screen.getByText(
        /Auto-detects Codex, Claude Code, Antigravity, Grok, OpenCode, and OMP/,
      ),
    ).toBeVisible();

    // Only the active config (Codex by default) is rendered until switched.
    expect(
      screen.getByText("~/.codex/config.toml", { exact: false }),
    ).toBeVisible();
    expect(screen.getByText(/model_provider = "hub-william"/)).toBeVisible();
    expect(screen.getByText(/experimental_bearer_token/)).toBeVisible();
    expect(screen.queryByText(/ANTHROPIC_BASE_URL/)).toBeNull();
    expect(screen.queryByText(/GOOGLE_GEMINI_BASE_URL/)).toBeNull();
    expect(screen.queryByText(/\[model\.grok-build\]/)).toBeNull();

    // Switch to Claude Code via the Manual config popover.
    await user.click(screen.getByRole("button", { name: "Codex" }));
    await user.click(screen.getByRole("button", { name: /Claude Code/ }));

    expect(screen.getByText(/ANTHROPIC_BASE_URL/)).toBeVisible();
    expect(screen.queryByText(/model_provider = "hub-william"/)).toBeNull();

    // Switch to Antigravity (AGY) environment via the popover.
    await user.click(screen.getByRole("button", { name: "Claude Code" }));
    await user.click(
      screen.getByRole("button", { name: /Antigravity \(AGY\) environment/ }),
    );

    expect(screen.getByText(/GOOGLE_GEMINI_BASE_URL/)).toBeVisible();
    expect(screen.getByText(/GEMINI_API_KEY/)).toBeVisible();

    // Switch to Grok via the popover.
    await user.click(
      screen.getByRole("button", { name: "Antigravity (AGY) environment" }),
    );
    await user.click(screen.getByRole("button", { name: /Grok/ }));

    expect(screen.getByText(/\[model\.grok-build\]/)).toBeVisible();
  });

  it("does not open removed opencode or omp tool sheets", () => {
    renderTools("/tools?node=opencode");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("finds DOWNLOAD REEL and copies a curl command with platform and URL options", async () => {
    const user = userEvent.setup();
    renderTools("/tools/synasapmob", "synasapmob");

    await user.type(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
      "tiktok",
    );
    await user.click(screen.getByRole("button", { name: /DOWNLOAD REEL/ }));

    expect(
      screen.getByRole("heading", { name: "How to use via API" }),
    ).toBeVisible();
    expect(
      screen.getByText(
        `curl -fsSL ${window.location.origin}/tools/@synasapmob/download-reel.sh | bash -s -- --platform=tiktok --url='REEL_URL'`,
      ),
    ).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "Download Reel" }),
    ).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Copy" }));
    expect(await navigator.clipboard.readText()).toBe(
      `curl -fsSL ${window.location.origin}/tools/@synasapmob/download-reel.sh | bash -s -- --platform=tiktok --url='REEL_URL'`,
    );
    expect(screen.getByRole("button", { name: "Copied" })).toBeVisible();
  });

  it("lists a contributor's tools as plain cards", () => {
    renderTools("/tools/synasapmob", "synasapmob");

    for (const name of [
      "DOWNLOAD REEL",
      "TEXT TO AUDIO",
      "AUDIO TO TEXT",
      "LINK SKILLS",
      "MEMORY",
    ]) {
      expect(screen.getByRole("heading", { name })).toBeVisible();
    }
    expect(screen.getAllByRole("heading", { level: 3 })).toHaveLength(5);
    expect(
      within(screen.getByRole("list")).getAllByText("@synasapmob"),
    ).toHaveLength(5);
    expect(screen.queryByRole("heading", { name: "SKILLS" })).toBeNull();
  });

  it("offers link.sh for every skill, one skill or a contributor's, and from your own computer", () => {
    renderTools("/tools/synasapmob?node=link-skills", "synasapmob");

    const linkCommand = `curl -fsSL ${window.location.origin}/tools/@synasapmob/link-skills/link.sh | bash`;

    expect(screen.getByRole("heading", { name: "Link skills" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Files (2)" })).toBeVisible();
    expect(screen.getByText("1. Every skill of Hub William")).toBeVisible();
    expect(screen.getByText(linkCommand)).toBeVisible();
    expect(
      screen.getByText("2. One skill, or all of a contributor's"),
    ).toBeVisible();
    expect(
      screen.getByText(
        `${linkCommand} -s -- @synasapmob/frontend-convention @oso95/scroll-world`,
      ),
    ).toBeVisible();
    expect(screen.getByText(`${linkCommand} -s -- @oso95`)).toBeVisible();
    expect(screen.getByText(`${linkCommand} -s -- --list`)).toBeVisible();
    expect(screen.getByText("4. From your own computer")).toBeVisible();
    expect(
      screen.getByText(`${linkCommand} -s -- --path=~/skills/my-skill.md`),
    ).toBeVisible();
    expect(
      screen.getByText(`${linkCommand} -s -- --path=~/skills`),
    ).toBeVisible();
    expect(screen.getByText("5. Remove one")).toBeVisible();
    expect(
      screen.getByText(
        `curl -fsSL ${window.location.origin}/tools/@synasapmob/link-skills/unlink.sh | bash -s -- frontend-convention`,
      ),
    ).toBeVisible();
    expect(screen.queryByText(/trust/)).toBeNull();
    for (const script of ["link.sh", "unlink.sh"]) {
      expect(
        screen.getByRole("link", {
          name: `contributors/synasapmob/tools/link-skills/${script}`,
        }),
      ).toBeVisible();
    }
    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/tools/@synasapmob/link-skills.zip`,
    );
  });

  it("builds the job crawler command from tags in the sheet", async () => {
    const user = userEvent.setup();

    renderTools("/tools?node=job-crawler");

    const scriptUrl = `${window.location.origin}/tools/@default/job-crawler/job-crawler.py`;

    expect(screen.getByRole("heading", { name: "Job crawler" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Files (2)" })).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "Build your command" }),
    ).toBeVisible();
    expect(
      screen.getByRole("link", {
        name: "contributors/default/tools/job-crawler/job-crawler.py",
      }),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/tools/@default/job-crawler.zip`,
    );
    expect(screen.getByText(`curl -fsSL ${scriptUrl} | python3`)).toBeVisible();

    await user.click(screen.getByRole("button", { name: "HCM" }));
    await user.click(screen.getByRole("button", { name: "TopCV" }));

    expect(
      screen.getByText(
        `curl -fsSL ${scriptUrl} | python3 - --sources=topcv --location=HCM`,
      ),
    ).toBeVisible();
  });

  it("offers memory.py to run or to print as a table", () => {
    renderTools("/tools/synasapmob?node=memory", "synasapmob");

    const runCommand = `curl -fsSL ${window.location.origin}/tools/@synasapmob/memory/memory.py | python3`;

    expect(screen.getByRole("heading", { name: "Memory" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Files (1)" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "How to run" })).toBeVisible();
    expect(screen.getByText("1. Browse your agents' memory")).toBeVisible();
    expect(screen.getByText(runCommand)).toBeVisible();
    expect(screen.getByText("2. Print the table only")).toBeVisible();
    expect(screen.getByText(`${runCommand} - --list`)).toBeVisible();
    expect(
      screen.getByRole("link", {
        name: "contributors/synasapmob/tools/memory/memory.py",
      }),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Download all" })).toHaveAttribute(
      "href",
      `${window.location.origin}/tools/@synasapmob/memory.zip`,
    );
  });
});
