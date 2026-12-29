import { useMutation } from "@tanstack/react-query";
import { Building2, Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { organizationsService } from "@/services/organizations/organizations-service";
import type { OrganizationSummary } from "@/services/organizations/organizations-types";

import { columnHead, stickyHead } from "./organization-manage-column-head";
import OrganizationManageEmpty from "./organization-manage-empty";
import OrganizationManageRow from "./organization-manage-row";
import OrganizationManageRowSkeleton from "./organization-manage-row-skeleton";

const skeletonRows = [0, 1];

interface OrganizationManageTableProps {
  error: Error | null;
  loading: boolean;
  // The organization is now the default, or already was: the pages can show it.
  onChosen: (organization: OrganizationSummary) => void;
  onCreate: () => void;
  onRemove: (organization: OrganizationSummary) => void;
  onRetry: () => void;
  organizations: OrganizationSummary[];
  // The organization the Organization pages are showing right now.
  selectedId: string | null;
}

// The choice lives here, inside the open dialog, so a failed attempt is gone
// once the dialog closes instead of greeting the next visit.
export default function OrganizationManageTable({
  error,
  loading,
  onChosen,
  onCreate,
  onRemove,
  onRetry,
  organizations,
  selectedId,
}: OrganizationManageTableProps) {
  const chooseMutation = useMutation({
    mutationFn: (organization: OrganizationSummary) =>
      organizationsService.setDefault(organization.id),
    onSuccess: (_, organization) => onChosen(organization),
  });

  function select(organization: OrganizationSummary) {
    if (organization.isDefault) onChosen(organization);
    else chooseMutation.mutate(organization);
  }

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col gap-2">
      {loading ? (
        <p role="status" className="sr-only">
          Loading organizations
        </p>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
        >
          <p>{error.message || "Organizations could not be loaded."}</p>

          <Button
            className="mt-3"
            onClick={onRetry}
            size="sm"
            type="button"
            variant="outline"
          >
            Retry organizations
          </Button>
        </div>
      ) : (
        <div className="@container flex min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border border-zinc-200">
          <Table
            containerProps={{
              className: "min-h-0 overflow-auto overscroll-contain",
            }}
          >
            <TableHeader className={stickyHead()}>
              <TableRow className="hover:bg-transparent">
                <TableHead className={columnHead()}>Organization</TableHead>

                <TableHead className={columnHead()}>Owner</TableHead>

                <TableHead className={columnHead({ numeric: true })}>
                  Agents
                </TableHead>

                <TableHead className={columnHead({ numeric: true })}>
                  Members
                </TableHead>

                <TableHead className={columnHead()}>Created</TableHead>

                <TableHead className="h-9">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>

            <TableBody>
              {loading ? (
                skeletonRows.map((key) => (
                  <OrganizationManageRowSkeleton key={key} />
                ))
              ) : organizations.length > 0 ? (
                organizations.map((organization) => (
                  <OrganizationManageRow
                    key={organization.id}
                    choosing={chooseMutation.isPending}
                    onRemove={onRemove}
                    onSelect={select}
                    organization={organization}
                    selected={organization.id === selectedId}
                  />
                ))
              ) : (
                <OrganizationManageEmpty
                  columns={6}
                  description="Create one, or join one that invited you under Invitations."
                  icon={Building2}
                  title="No organizations yet"
                >
                  <Button onClick={onCreate} size="lg" type="button">
                    <Plus aria-hidden="true" />
                    New organization
                  </Button>
                </OrganizationManageEmpty>
              )}
            </TableBody>
          </Table>
        </div>
      )}

      {chooseMutation.error ? (
        <p role="alert" className="text-sm text-destructive">
          {chooseMutation.error.message}
        </p>
      ) : null}
    </section>
  );
}
