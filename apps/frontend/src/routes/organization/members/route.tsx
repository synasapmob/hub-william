import { useSearchParams } from "react-router";

import Flex from "@/components/ui/flex";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useOrganizationContext } from "@/hooks/use-organization-context";
import {
  useOrganizationAgentsQuery,
  useOrganizationUsageQuery,
} from "@/hooks/use-organization-queries";
import OrganizationDaysSelect from "@/routes/organization/components/organization-days-select";
import {
  isListedProvider,
  providerLabel,
} from "@/routes/organization/utils/organization-format";

import OrganizationInviteDialog from "./components/organization-invite-dialog";
import OrganizationMembersList from "./components/organization-members-list";

// What a filter holds while it lets everything through.
const ALL = "all";

export default function OrganizationMembersRoute() {
  const { organization } = useOrganizationContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const agentsQuery = useOrganizationAgentsQuery();
  const usageQuery = useOrganizationUsageQuery();
  // The website hides some providers. Their accounts are no filter either, but
  // what they served stays in the numbers.
  const agents = (agentsQuery.data ?? []).filter((agent) =>
    isListedProvider(agent.provider),
  );
  const connectionId = agents.find(
    (agent) => agent.id === searchParams.get("agent"),
  )?.id;
  const model = searchParams.get("model") || undefined;
  // A chosen model stays on the list in a range that has no usage of it.
  const models = new Set(model ? [model] : []);
  for (const row of usageQuery.data?.breakdown ?? [])
    if (row.model) models.add(row.model);

  // The page keeps its filters and its open row in the URL, so a link can lead
  // to them. Replacing the entry leaves Back to go to the page before.
  function changeParam(
    name: "agent" | "member" | "model",
    value: string | null,
  ) {
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value) next.set(name, value);
        else next.delete(name);

        return next;
      },
      { preventScrollReset: true, replace: true },
    );
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end gap-x-2 gap-y-3">
        <h1 className="mr-auto font-heading text-2xl font-semibold tracking-tight">
          Members
        </h1>

        {/* These go under the title until there is room next to it. */}
        <Flex className="order-last w-full flex-wrap gap-2 lg:order-0 lg:w-auto">
          <OrganizationDaysSelect />

          <Select
            onValueChange={(value) =>
              changeParam("agent", value === ALL ? null : value)
            }
            value={connectionId ?? ALL}
          >
            <SelectTrigger
              aria-label="Agent"
              className="h-9! max-w-40 bg-white text-xs"
            >
              <SelectValue />
            </SelectTrigger>

            <SelectContent>
              <SelectItem value={ALL}>All agents</SelectItem>

              {agents.map((agent) => (
                <SelectItem key={agent.id} value={agent.id}>
                  {providerLabel(agent.provider)} · @{agent.ownerUsername}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Select
            onValueChange={(value) =>
              changeParam("model", value === ALL ? null : value)
            }
            value={model ?? ALL}
          >
            <SelectTrigger
              aria-label="Model"
              className="h-9! max-w-40 bg-white text-xs"
            >
              <SelectValue />
            </SelectTrigger>

            <SelectContent>
              <SelectItem value={ALL}>All models</SelectItem>

              {Array.from(models)
                .sort()
                .map((name) => (
                  <SelectItem key={name} value={name}>
                    {name}
                  </SelectItem>
                ))}
            </SelectContent>
          </Select>
        </Flex>

        {/* Until the role is known the button keeps its place. */}
        {organization === null ? (
          <Skeleton className="h-9 w-24 rounded-lg bg-zinc-200" />
        ) : (
          <OrganizationInviteDialog organization={organization} />
        )}
      </header>

      <OrganizationMembersList
        connectionId={connectionId}
        model={model}
        onOpen={(id) => changeParam("member", id)}
        openId={searchParams.get("member")}
      />
    </div>
  );
}
