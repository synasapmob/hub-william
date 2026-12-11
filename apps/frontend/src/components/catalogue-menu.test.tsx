import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import CatalogueMenu from "./catalogue-menu";

const CONTRIBUTORS = [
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
  it("names the catalogue that is open", () => {
    renderMenu("bob");

    expect(
      screen.getByRole("button", { name: /Catalogue\s*@bob/ }),
    ).toBeVisible();
  });

  it("links the shared catalogue and each contributor under its base, with their counts", async () => {
    const user = userEvent.setup();
    renderMenu();

    await user.click(screen.getByRole("button", { name: /Catalogue\s*All/ }));

    expect(
      screen.getByRole("link", { name: /All\s*by system/ }),
    ).toHaveAttribute("href", "/extensions");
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
    expect(screen.getByRole("link", { name: /All\s*by system/ })).toBeVisible();

    await user.clear(
      screen.getByRole("searchbox", { name: "Search catalogues" }),
    );
    await user.type(
      screen.getByRole("searchbox", { name: "Search catalogues" }),
      "zzz",
    );

    expect(screen.getByText("No contributor matches “zzz”.")).toBeVisible();
  });
});
