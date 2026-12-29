import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { organizationsService } from "@/services/organizations/organizations-service";
import type {
  OrganizationInvitation,
  OrganizationSummary,
} from "@/services/organizations/organizations-types";
import {
  MY_ORGANIZATION_TAB,
  type OrganizationManageTab,
} from "@/utils/utils.organization-tabs";
import createQueryClient from "@/utils/utils.query-client";

import { ORGANIZATION_NAME_FIELD_ID } from "./organization-create-form";
import OrganizationManageDialog from "./organization-manage-dialog";

const owned: OrganizationSummary = {
  agentCount: 2,
  createdAt: "2026-10-01T00:00:00Z",
  description: null,
  id: "11111111-1111-4111-8111-111111111111",
  isDefault: true,
  memberCount: 3,
  name: "Team Demo",
  ownerUsername: "minh",
  role: "owner",
};
const joined: OrganizationSummary = {
  ...owned,
  id: "22222222-2222-4222-8222-222222222222",
  isDefault: false,
  name: "Design Studio",
  ownerUsername: "lan",
  role: "member",
};
const invitation: OrganizationInvitation = {
  createdAt: "2026-10-02T00:00:00Z",
  id: "33333333-3333-4333-8333-333333333333",
  invitedByUsername: "linh",
  organizationId: "44444444-4444-4444-8444-444444444444",
  organizationName: "Studio Mây",
};

afterEach(() => vi.restoreAllMocks());

interface HarnessProps {
  invitations: OrganizationInvitation[];
  organizations: OrganizationSummary[];
}

function Harness({ invitations, organizations }: HarnessProps) {
  const [tab, setTab] = useState<OrganizationManageTab | null>(
    MY_ORGANIZATION_TAB,
  );

  return (
    <QueryClientProvider client={createQueryClient()}>
      <OrganizationManageDialog
        invitations={invitations}
        invitationsError={null}
        invitationsLoading={false}
        onChosen={vi.fn()}
        onClose={() => setTab(null)}
        onJoined={() => setTab(MY_ORGANIZATION_TAB)}
        onRetryInvitations={vi.fn()}
        onRetryOrganizations={vi.fn()}
        onTabChange={setTab}
        organizations={organizations}
        organizationsError={null}
        organizationsLoading={false}
        selectedId={organizations[0]?.id ?? null}
        tab={tab}
      />
    </QueryClientProvider>
  );
}

describe("OrganizationManageDialog", () => {
  it("offers Delete to an owner and Leave to a member", () => {
    render(<Harness invitations={[]} organizations={[owned, joined]} />);

    expect(
      screen.getByRole("button", { name: /^Delete\s*Team Demo$/ }),
    ).toBeVisible();
    expect(
      screen.getByRole("button", { name: /^Leave\s*Design Studio$/ }),
    ).toBeVisible();
  });

  it("keeps invitations in their own tab and returns to Joined after joining", async () => {
    const accept = vi
      .spyOn(organizationsService, "acceptInvitation")
      .mockResolvedValue({ ...joined, name: "Studio Mây" });
    const user = userEvent.setup();
    render(<Harness invitations={[invitation]} organizations={[owned]} />);

    expect(screen.queryByText("Studio Mây")).not.toBeInTheDocument();
    await user.click(
      screen.getByRole("tab", {
        name: /^Invitations\s*1\s*pending invitation$/,
      }),
    );
    expect(screen.getByRole("cell", { name: "@linh" })).toBeVisible();
    await user.click(
      screen.getByRole("button", { name: /^Join\s*Studio Mây$/ }),
    );

    expect(accept).toHaveBeenCalledWith(invitation.id);
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /^Joined/ })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
  });

  it("closes on the page's create form from the empty Joined tab", async () => {
    const user = userEvent.setup();
    render(
      <>
        <input aria-label="Name" id={ORGANIZATION_NAME_FIELD_ID} />

        <Harness invitations={[]} organizations={[]} />
      </>,
    );

    await user.click(screen.getByRole("button", { name: "New organization" }));

    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveFocus();
  });

  it("explains each empty tab under its table head", async () => {
    const user = userEvent.setup();
    render(<Harness invitations={[]} organizations={[]} />);

    expect(screen.getByText("No organizations yet")).toBeVisible();
    expect(screen.getByRole("tab", { name: "Joined" })).toBeVisible();
    await user.click(screen.getByRole("tab", { name: "Invitations" }));
    expect(
      screen.getByRole("columnheader", { name: "Invited by" }),
    ).toBeVisible();
    expect(screen.getByText("No invitations")).toBeVisible();
  });
});
