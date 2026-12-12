import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import { extensionsService } from "@/services/extensions/extensions-service";

import ExtensionsCatalog from "./extensions-catalog";

function renderExtensions(contributor: string | null = null) {
  return render(
    <MemoryRouter
      initialEntries={[
        contributor ? `/extensions/${contributor}` : "/extensions",
      ]}
    >
      <ExtensionsCatalog contributor={contributor} />
    </MemoryRouter>,
  );
}

describe("ExtensionsCatalog", () => {
  it("lists every extension of every contributor as a card that opens its own page", () => {
    renderExtensions();

    expect(screen.getByRole("heading", { name: "Extensions" })).toBeVisible();

    const extensions = extensionsService.extensions();

    expect(extensions.length).toBeGreaterThan(0);
    for (const extension of extensions) {
      expect(
        screen.getByRole("link", { name: new RegExp(extension.title, "i") }),
      ).toHaveAttribute("href", extension.href);
    }

    expect(screen.getByRole("link", { name: /JOBS/ })).toHaveAttribute(
      "href",
      "/extensions/jobs",
    );
    expect(screen.getByRole("link", { name: /AUTO GPLX/ })).toHaveAttribute(
      "href",
      "/extensions/auto-gplx",
    );
    expect(screen.getAllByText("@default")).toHaveLength(extensions.length);
  });

  it("has what the Tools page has above the cards: search, catalogue menu, count and Contribute", () => {
    renderExtensions();

    expect(
      screen.getByRole("searchbox", { name: "Search the catalogue" }),
    ).toHaveAttribute("placeholder", "Search extensions...");
    expect(
      screen.getByRole("button", { name: /Catalogue\s*All/ }),
    ).toBeVisible();
    expect(screen.getByText(/extensions$/)).toHaveTextContent(
      `${extensionsService.extensions().length} extensions`,
    );
    expect(screen.getByRole("link", { name: "Contribute" })).toHaveAttribute(
      "href",
      "https://github.com/synasapmob/hub-william",
    );
  });

  it("searches the name and what an extension does, and says when nothing matches", async () => {
    const user = userEvent.setup();
    renderExtensions();

    const search = screen.getByRole("searchbox", {
      name: "Search the catalogue",
    });

    await user.type(search, "gplx");

    expect(screen.getByRole("link", { name: /AUTO GPLX/ })).toBeVisible();
    expect(screen.queryByRole("link", { name: /JOBS/ })).toBeNull();

    await user.clear(search);
    await user.type(search, "career pages");

    expect(screen.getByRole("link", { name: /JOBS/ })).toBeVisible();
    expect(screen.queryByRole("link", { name: /AUTO GPLX/ })).toBeNull();

    await user.clear(search);
    await user.type(search, "zzzz");

    expect(screen.getByText("No extension matches “zzzz”.")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Clear search" }));

    expect(screen.getByRole("link", { name: /JOBS/ })).toBeVisible();
    expect(screen.getByRole("link", { name: /AUTO GPLX/ })).toBeVisible();
  });

  it("opens the catalogue menu, which leads back to all contributors and to default", async () => {
    const user = userEvent.setup();
    renderExtensions();

    await user.click(screen.getByRole("button", { name: /Catalogue\s*All/ }));

    expect(
      screen.getByRole("link", { name: "All Contributors" }),
    ).toHaveAttribute("href", "/extensions");
    expect(
      screen.getByRole("link", { name: /default\s*\d+$/ }),
    ).toHaveAttribute("href", "/extensions/default");
  });

  it("opens the catalogue of default, which is what Hub William ships", () => {
    renderExtensions("default");

    expect(
      screen.getByRole("button", { name: /Catalogue\s*@default/ }),
    ).toBeVisible();
    expect(screen.getByRole("searchbox")).toHaveAttribute(
      "placeholder",
      "Search @default's extensions...",
    );
    expect(screen.getByRole("link", { name: /JOBS/ })).toBeVisible();
    expect(screen.getByRole("link", { name: /AUTO GPLX/ })).toBeVisible();
  });

  it("opens the catalogue of a contributor who has none yet, and says so", () => {
    renderExtensions("alice");

    expect(
      screen.getByRole("button", { name: /Catalogue\s*@alice/ }),
    ).toBeVisible();
    expect(screen.getByRole("searchbox")).toHaveAttribute(
      "placeholder",
      "Search @alice's extensions...",
    );
    expect(screen.getByText("No extensions here yet.")).toBeVisible();
    expect(screen.queryByRole("link", { name: /JOBS/ })).toBeNull();
  });
});
