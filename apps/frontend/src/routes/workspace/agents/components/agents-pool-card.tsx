import { useCallback } from "react";
import {
  skipToken,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { ExternalLink, ShieldAlert, Trash2, X } from "lucide-react";

import AgentsCredentialRefresh from "@/components/agents-credential-refresh";
import AgentsProviderIcon from "@/components/agents-provider-icon";
import AgentsUsageMetrics from "@/components/agents-usage-metrics";
import Flex from "@/components/ui/flex";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { agentService } from "@/services/agent/agent-service";
import type { AgentPool } from "@/services/agent/agent-types";
import {
  agentPoolAvailabilityLabel,
  agentProviderShowsUsage,
} from "@/utils/utils.agent-pools";
import { invalidateAgentQueries } from "@/utils/utils.agent-queries";

import AgentsAvatarStack from "./agents-avatar-stack";
import AgentsPoolMembers from "./agents-pool-members";

interface AgentsPoolCardProps {
  currentUsername: string | null;
  onClose: () => void;
  onResetCredits?: () => Promise<void>;
  pool: AgentPool;
}

export default function AgentsPoolCard({
  currentUsername,
  onClose,
  onResetCredits,
  pool,
}: AgentsPoolCardProps) {
  const queryClient = useQueryClient();
  const owned = pool.owner.username === currentUsername;
  const connectionQuery = useQuery({
    queryFn: owned ? () => agentService.getConnection(pool.id) : skipToken,
    queryKey: [
      ...agentService.connectionsQueryKey,
      "pool-availability",
      pool.id,
    ],
  });
  const refreshAgentData = useCallback(
    () => invalidateAgentQueries(queryClient),
    [queryClient],
  );
  const refreshMutation = useMutation({
    mutationFn: () => agentService.refreshConnection(pool.id),
    onSuccess: refreshAgentData,
  });
  const deleteMutation = useMutation({
    mutationFn: () => agentService.disconnect(pool.id),
    onSuccess: () => {
      // Reading the list again waits for every provider's usage, so take the
      // deleted account out now. That also closes this card.
      queryClient.setQueriesData<AgentPool[]>(
        { queryKey: agentService.poolsQueryKey },
        (pools) => pools?.filter(({ id }) => id !== pool.id),
      );

      return refreshAgentData();
    },
  });
  const busy = refreshMutation.isPending || deleteMutation.isPending;

  // The provider asked for verification, so only the account owner can clear
  // this state and the link it sent is the way to do it.
  const validationUrl =
    pool.availability.status === "reauth_required"
      ? pool.availability.validationUrl
      : undefined;

  return (
    <article
      aria-label={`${pool.agent} account ${pool.accountLabel} details`}
      className="min-w-0 overflow-hidden bg-white"
    >
      <header className="border-b border-zinc-100 p-5">
        <Flex className="items-start justify-between gap-3">
          <Flex className="min-w-0 items-center gap-2.5">
            <AgentsProviderIcon provider={pool.agent} />

            <div className="min-w-0">
              <Flex className="flex-wrap items-center gap-2">
                <p className="text-[10px] font-medium tracking-wider text-zinc-500 uppercase">
                  {pool.agent}
                </p>

                <Badge
                  variant="secondary"
                  className="text-[9px] font-normal uppercase"
                >
                  {pool.plan}
                </Badge>
              </Flex>

              <h3 className="mt-0.5 truncate font-mono text-xs font-semibold">
                {pool.accountLabel}
              </h3>
            </div>
          </Flex>

          <Button
            type="button"
            size="icon-sm"
            variant="ghost"
            className="-mt-1 -mr-1 shrink-0 text-zinc-400"
            onClick={onClose}
          >
            <X aria-hidden="true" className="size-4" />
            <span className="sr-only">
              Close {pool.agent} account {pool.accountLabel} details
            </span>
          </Button>
        </Flex>
      </header>

      <div className="space-y-5 p-5">
        {validationUrl ? (
          <Alert>
            <ShieldAlert aria-hidden="true" />
            <AlertTitle>Verify this account with Google</AlertTitle>
            <AlertDescription className="space-y-2">
              <p>
                Google asked for account verification, so this account cannot
                serve requests until its owner completes it.
              </p>

              <Button asChild size="sm" variant="outline">
                <a href={validationUrl} rel="noreferrer" target="_blank">
                  Verify with Google
                  <ExternalLink aria-hidden="true" />
                </a>
              </Button>
            </AlertDescription>
          </Alert>
        ) : null}

        {agentProviderShowsUsage(pool.agent) ? (
          <AgentsUsageMetrics
            onResetCredits={onResetCredits}
            provider={pool.agent}
            usage={pool.usage}
          />
        ) : null}

        <AgentsPoolMembers owned={owned} pool={pool} />

        <dl className="space-y-2 border-t border-zinc-100 pt-4 text-[11px]">
          <Flex className="items-center justify-between gap-3">
            <dt className="text-zinc-400">Owner</dt>

            <dd className="truncate">{pool.owner.username}</dd>
          </Flex>

          <Flex className="items-center justify-between gap-3">
            <dt className="text-zinc-400">Connected</dt>

            <dd>
              <time dateTime={pool.createdAt}>
                {agentService.createdLabel(pool.createdAt)}
              </time>
            </dd>
          </Flex>

          <Flex className="items-center justify-between gap-3">
            <dt className="text-zinc-400">Status</dt>

            <dd>{agentPoolAvailabilityLabel(pool)}</dd>
          </Flex>

          {pool.availability.status === "rate_limited" &&
          pool.availability.retryAt ? (
            <Flex className="items-center justify-between gap-3">
              <dt className="text-zinc-400">Retry after</dt>

              <dd>
                <time dateTime={pool.availability.retryAt}>
                  {new Date(pool.availability.retryAt).toLocaleString()}
                </time>
              </dd>
            </Flex>
          ) : null}
        </dl>

        {connectionQuery.data?.failureMessage ? (
          <p className="text-xs text-zinc-700">
            {connectionQuery.data.failureMessage}
          </p>
        ) : null}
      </div>

      {owned ? (
        <footer className="space-y-3 border-t border-zinc-100 bg-zinc-50/60 px-5 py-3">
          <AgentsCredentialRefresh
            disabled={busy}
            onRefresh={() => refreshMutation.mutateAsync()}
            onRefreshComplete={refreshAgentData}
          >
            <Button
              disabled={busy}
              onClick={() => deleteMutation.mutate()}
              size="sm"
              variant="destructive"
            >
              <Trash2 aria-hidden="true" data-icon="inline-start" />
              Delete
            </Button>
          </AgentsCredentialRefresh>

          {deleteMutation.error ? (
            <p role="alert" className="text-xs text-destructive">
              {deleteMutation.error.message}
            </p>
          ) : null}
        </footer>
      ) : (
        <footer className="flex items-center justify-between gap-3 border-t border-zinc-100 bg-zinc-50/60 px-5 py-3">
          <AgentsAvatarStack people={pool.members} />

          <Button type="button" size="sm" variant="outline" disabled>
            Joined
          </Button>
        </footer>
      )}
    </article>
  );
}
