import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import CatalogueMenu from "./catalogue-menu";

const CONTRIBUTORS = [
  { name: "default", count: 2 },
  { name: "alice", count: 3 },
  { name: "bob", count: 1 },
];

function renderMenu(contributor: string | null = null) {
  return render(
    <MemoryRouter>
      <CatalogueMenu
        base="/extensions"
        contributor={contributor}
        contributors={CONTRIBUTORS}
      />
    </MemoryRouter>,
  );
}

describe("CatalogueMenu", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("names the catalogue that is open", () => {
    renderMenu("bob");

    expect(
      screen.getByRole("button", { name: /Catalogue\s*@bob/ }),
    ).toBeVisible();
  });

  it("links everyone's catalogue and each contributor, default among them, under its base, with their counts", async () => {
    const user = userEvent.setup();
    renderMenu();

    await user.click(screen.getByRole("button", { name: /Catalogue\s*All/ }));

    expect(
      screen.getByRole("link", { name: "All Contributors" }),
    ).toHaveAttribute("href", "/extensions");
    expect(screen.getByRole("link", { name: /default/ })).toHaveAttribute(
      "href",
      "/extensions/default",
    );
    expect(screen.getByRole("link", { name: /default/ })).toHaveTextContent(
      "2",
    );
    expect(screen.getByRole("link", { name: /alice/ })).toHaveAttribute(
      "href",
      "/extensions/alice",
    );
    expect(screen.getByRole("link", { name: /alice/ })).toHaveTextContent("3");
    expect(screen.getByRole("link", { name: /bob/ })).toHaveAttribute(
      "href",
      "/extensions/bob",
    );
  });

  it("filters the contributors by what is typed and keeps the way back to All", async () => {
    const user = userEvent.setup();
    renderMenu();

    await user.click(screen.getByRole("button", { name: /Catalogue\s*All/ }));
    await user.type(
      screen.getByRole("searchbox", { name: "Search catalogues" }),
      "bo",
    );

    expect(screen.getByRole("link", { name: /bob/ })).toBeVisible();
    expect(screen.queryByRole("link", { name: /alice/ })).toBeNull();
    expect(
      screen.getByRole("link", { name: "All Contributors" }),
    ).toBeVisible();

    await user.clear(
      screen.getByRole("searchbox", { name: "Search catalogues" }),
    );
    await user.type(
      screen.getByRole("searchbox", { name: "Search catalogues" }),
      "zzz",
    );

    expect(screen.getByText("No contributor matches “zzz”.")).toBeVisible();
  });

  it("shows the logo of Hub William for default, which has no account, and an account's picture for the rest", async () => {
    // jsdom loads no image, and an avatar draws its picture only once it has loaded.
    vi.stubGlobal(
      "Image",
      class extends EventTarget {
        complete = false;
        naturalWidth = 0;
        crossOrigin: string | null = null;
        referrerPolicy = "";

        set src(_value: string) {
          queueMicrotask(() => {
            this.complete = true;
            this.naturalWidth = 1;
            this.dispatchEvent(new Event("load"));
          });
        }
      },
    );
    const user = userEvent.setup();
    const { baseElement } = renderMenu();

    await user.click(screen.getByRole("button", { name: /Catalogue\s*All/ }));

    const picture = (name: RegExp) =>
      within(screen.getByRole("link", { name })).findByRole("presentation", {
        hidden: true,
      });

    expect(await picture(/default/)).toHaveAttribute("src", "/logo.png");
    expect(await picture(/alice/)).toHaveAttribute(
      "src",
      "https://github.com/alice.png?size=64",
    );
    expect(baseElement.textContent).not.toContain("by system");
  });
});
