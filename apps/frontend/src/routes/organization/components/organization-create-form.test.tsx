import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import OrganizationCreateForm from "./organization-create-form";

async function submitName(name: string) {
  const user = userEvent.setup();
  const create = vi.fn().mockResolvedValue(undefined);
  render(<OrganizationCreateForm onCreate={create} />);

  await user.click(screen.getByLabelText("Organization name"));
  await user.paste(name);
  await user.click(screen.getByRole("button", { name: "Create organization" }));

  return create;
}

describe("OrganizationCreateForm", () => {
  it("accepts 20 letters, however their accents are encoded", async () => {
    const create = await submitName("ế".repeat(20).normalize("NFD"));

    expect(create).toHaveBeenCalledWith({
      description: "",
      name: "ế".repeat(20).normalize("NFC"),
    });
  });

  it("rejects a longer name without calling the API", async () => {
    const create = await submitName("a".repeat(21));

    expect(
      await screen.findByText("Use 20 characters or fewer."),
    ).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });
});
