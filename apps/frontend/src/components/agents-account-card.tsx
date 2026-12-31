import type { ComponentProps } from "react";
import { tv } from "tailwind-variants";

import { Badge } from "@/components/ui/badge";
import Flex from "@/components/ui/flex";
import type { AgentPool } from "@/services/agent/agent-types";
import {
  agentPoolAvailabilityLabel,
  agentPoolUsageSummary,
} from "@/utils/utils.agent-pools";

const card = tv({
  base: "relative z-10 grid w-full min-w-0 items-center gap-3 rounded-xl border bg-white p-4 text-left shadow-xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-500 sm:grid-cols-[minmax(0,1fr)_auto]",
  variants: {
    selected: {
      true: "border-indigo-300 ring-1 ring-indigo-100",
      false: "border-zinc-200 hover:border-zinc-400",
    },
    needsReconnect: {
      true: "border-red-300 ring-red-100 hover:border-red-400",
    },
  },
});

interface AgentsAccountCardProps extends Omit<
  ComponentProps<"button">,
  "children"
> {
  account: Pick<
    AgentPool,
    "accountLabel" | "agent" | "availability" | "id" | "plan" | "usage"
  >;
  dialogId: string;
  ownerUsername: string;
  selected: boolean;
}

/** An account in the Workspace and Organization lists; opens its details. */
export default function AgentsAccountCard({
  account,
  className,
  dialogId,
  ownerUsername,
  selected,
  ...props
}: AgentsAccountCardProps) {
  // Red is for an expired login alone: every other state clears by itself.
  const needsReconnect = account.availability.status === "reauth_required";
  const usage = agentPoolUsageSummary(account);

  return (
    <button
      type="button"
      {...props}
      aria-controls={selected ? dialogId : undefined}
      aria-expanded={selected}
      aria-haspopup="dialog"
      aria-label={`Open ${account.agent} account ${account.accountLabel}`}
      className={card({ className, needsReconnect, selected })}
      data-agent-node={`account:${account.id}`}
    >
      <div className="min-w-0 space-y-1">
        <p className="truncate font-mono text-xs font-semibold text-zinc-900">
          {account.accountLabel}
        </p>

        <p className="text-[11px] text-zinc-500">
          {account.agent} {account.plan}
        </p>

        <p className="truncate text-[11px] text-zinc-400">
          Linked by @{ownerUsername}
        </p>
      </div>

      <Flex className="items-center gap-2">
        <Badge variant={needsReconnect ? "destructive" : "secondary"}>
          {agentPoolAvailabilityLabel(account)}
        </Badge>

        {usage ? (
          <p className="border-l border-zinc-200 pl-2 text-[11px] text-zinc-500">
            {usage}
          </p>
        ) : null}
      </Flex>
    </button>
  );
}
