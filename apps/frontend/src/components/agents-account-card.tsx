import { useState } from "react";
import { tv } from "tailwind-variants";

import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import type { AgentPool } from "@/services/agent/agent-types";
import {
  agentPoolAvailabilityLabel,
  agentProviderShowsUsage,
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

interface AgentsAccountCardProps {
  account: Pick<
    AgentPool,
    "accountLabel" | "agent" | "availability" | "id" | "plan" | "usage"
  >;
  dialogId: string;
  onOpen: (button: HTMLButtonElement) => void;
  ownerUsername: string;
  selected: boolean;
}

/**
 * An account in the Workspace and Organization lists. It opens the account's
 * details and shows its usage in a tooltip.
 */
export default function AgentsAccountCard({
  account,
  dialogId,
  onOpen,
  ownerUsername,
  selected,
}: AgentsAccountCardProps) {
  const [tooltipOpen, setTooltipOpen] = useState(false);

  // Red is for an expired login alone: every other state clears by itself.
  const needsReconnect = account.availability.status === "reauth_required";

  // An account that needs a login has no usage to read, so it gets no tooltip.
  const showUsage =
    !needsReconnect &&
    agentProviderShowsUsage(account.agent) &&
    account.usage.some((item) => item.value !== "Unavailable");

  return (
    <Tooltip
      delayDuration={100}
      onOpenChange={(open) => setTooltipOpen(showUsage && open)}
      open={showUsage && tooltipOpen}
    >
      <TooltipTrigger asChild>
        <button
          aria-controls={selected ? dialogId : undefined}
          aria-expanded={selected}
          aria-haspopup="dialog"
          aria-label={`Open ${account.agent} account ${account.accountLabel}`}
          className={card({ needsReconnect, selected })}
          data-agent-node={`account:${account.id}`}
          onClick={(event) => onOpen(event.currentTarget)}
          type="button"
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

          <Badge variant={needsReconnect ? "destructive" : "secondary"}>
            {agentPoolAvailabilityLabel(account)}
          </Badge>
        </button>
      </TooltipTrigger>

      {showUsage ? (
        <TooltipContent
          className="block max-w-72 space-y-2"
          side="top"
          sideOffset={8}
        >
          {account.usage.map((item) => (
            <div key={item.label}>
              <p>
                {item.label}: {item.value}
              </p>

              {item.detail && item.value !== "Unavailable" ? (
                <p className="mt-0.5 text-[10px] opacity-75">{item.detail}</p>
              ) : null}
            </div>
          ))}
        </TooltipContent>
      ) : null}
    </Tooltip>
  );
}
