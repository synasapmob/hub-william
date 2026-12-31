import { useState } from "react";

import AgentsAccountCard from "@/components/agents-account-card";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import type { AgentPool } from "@/services/agent/agent-types";
import { agentProviderShowsUsage } from "@/utils/utils.agent-pools";

interface AgentsAccountRowProps {
  onOpen: (button: HTMLButtonElement) => void;
  pool: AgentPool;
  selected: boolean;
}

export default function AgentsAccountRow({
  onOpen,
  pool,
  selected,
}: AgentsAccountRowProps) {
  const showUsage = agentProviderShowsUsage(pool.agent);
  const [tooltipOpen, setTooltipOpen] = useState(false);

  return (
    <Tooltip
      open={showUsage && tooltipOpen}
      onOpenChange={(open) => setTooltipOpen(showUsage && open)}
    >
      <TooltipTrigger asChild>
        <AgentsAccountCard
          account={pool}
          dialogId={`agent-info-${pool.id}`}
          onClick={(event) => onOpen(event.currentTarget)}
          ownerUsername={pool.owner.username}
          selected={selected}
        />
      </TooltipTrigger>

      {showUsage ? (
        <TooltipContent
          side="top"
          sideOffset={8}
          className="block max-w-72 space-y-2"
        >
          {pool.usage.length ? (
            pool.usage.map((item) => (
              <div key={item.label}>
                <p>
                  {item.label}: {item.value}
                </p>

                {item.detail && item.value !== "Unavailable" ? (
                  <p className="mt-0.5 text-[10px] opacity-75">{item.detail}</p>
                ) : null}
              </div>
            ))
          ) : (
            <p>Usage unavailable</p>
          )}
        </TooltipContent>
      ) : null}
    </Tooltip>
  );
}
