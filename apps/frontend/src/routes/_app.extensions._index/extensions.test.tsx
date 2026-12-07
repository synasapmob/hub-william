import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import { EXTENSIONS } from "@/services/extensions/extensions-catalog";

import ExtensionsRoute from "./route";

describe("ExtensionsRoute", () => {
  it("lists every extension as a link to its own page", () => {
    render(
      <MemoryRouter initialEntries={["/extensions"]}>
        <ExtensionsRoute />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "Extensions" })).toBeVisible();

    for (const extension of EXTENSIONS) {
      expect(
        screen.getByRole("link", { name: new RegExp(extension.title) }),
      ).toHaveAttribute("href", extension.href);
    }

    expect(screen.getByRole("link", { name: /Jobs/ })).toHaveAttribute(
      "href",
      "/extensions/jobs",
    );

    expect(screen.getByRole("link", { name: /Auto GPLX/ })).toHaveAttribute(
      "href",
      "/extensions/auto-gplx",
    );
  });
});
