import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "react-router";

import { Button } from "@/components/ui/button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import Flex from "@/components/ui/flex";
import { useWorkspaceSession } from "@/components/workspace-shell/workspace-shell-session-context";
import AgentsConnectDialog from "@/components/agents-connect-dialog";
import AgentsGatewayKeyDialog from "@/components/agents-gateway-key-dialog";
import {
  AgentServiceError,
  agentService,
} from "@/services/agent/agent-service";
import type { AgentPool } from "@/services/agent/agent-types";
import { agentPoolUsageAfterReset } from "@/utils/utils.agent-pools";

import AgentsExplorer from "./components/agents-explorer";

export default function AgentsRoute() {
  const session = useWorkspaceSession();
  const queryClient = useQueryClient();
  const poolsQuery = useQuery({
    enabled: session.user !== null,
    queryFn: () => agentService.listPools(),
    queryKey: [...agentService.poolsQueryKey, session.user?.id ?? "guest"],
  });
  const resetCreditsMutation = useMutation({
    mutationFn: (poolId: string) => agentService.resetCredits(poolId),
    onSuccess: (_, poolId) => {
      // The provider's usage endpoint can lag the reset, so update the pool the
      // owner just reset instead of refetching the stale windows.
      queryClient.setQueriesData<AgentPool[]>(
        { queryKey: agentService.poolsQueryKey },
        (pools) =>
          pools?.map((pool) =>
            pool.id === poolId
              ? { ...pool, usage: agentPoolUsageAfterReset(pool.usage) }
              : pool,
          ),
      );
    },
  });
  const signedOut = session.status === "guest";

  return (
    <section
      aria-labelledby="agents-title"
      className="relative isolate flex min-h-0 flex-1 flex-col overflow-hidden px-4 pt-6 pb-4 sm:px-6 lg:px-8 lg:pt-8"
    >
      <div
        aria-hidden="true"
        className="canvas-grid-dots absolute inset-0 -z-20 opacity-45"
      />
      <div
        aria-hidden="true"
        className="absolute top-0 right-0 -z-10 size-80 rounded-full bg-indigo-200/30 blur-3xl"
      />

      <Flex className="mx-auto min-h-0 w-full max-w-400 flex-1 flex-col">
        <header className="flex shrink-0 flex-wrap items-end justify-between gap-4 border-b border-zinc-200/80 pb-5 sm:gap-6">
          <div>
            <h1
              id="agents-title"
              className="font-heading text-3xl font-bold tracking-tight"
            >
              Agents
            </h1>

            <p className="mt-2 max-w-lg text-sm/relaxed text-zinc-500">
              Find your provider. Select an account to explore usage and access.
            </p>
          </div>

          <Flex className="flex-wrap items-center gap-2">
            <Button asChild className="h-10 px-4" variant="outline">
              <Link to="/tools?node=default/gateway">
                <Download aria-hidden="true" />
                Install
              </Link>
            </Button>

            <AgentsGatewayKeyDialog />

            <AgentsConnectDialog
              onConnected={() =>
                void queryClient.invalidateQueries({
                  queryKey: agentService.poolsQueryKey,
                })
              }
            />
          </Flex>
        </header>

        {poolsQuery.error ? (
          <Alert className="mt-5 shrink-0" variant="destructive">
            <AlertDescription>
              {poolsQuery.error instanceof AgentServiceError
                ? poolsQuery.error.message
                : "The account pools could not be loaded."}
            </AlertDescription>
          </Alert>
        ) : null}

        {signedOut || poolsQuery.data?.length === 0 ? (
          <div className="mt-6 rounded-2xl border border-zinc-200 bg-white px-4 py-20 text-center">
            <h2 className="font-heading text-xl font-semibold">
              {signedOut ? "Your agents, in one place" : "No accounts yet"}
            </h2>

            <p className="mt-2 text-sm text-muted-foreground">
              {signedOut
                ? "Sign in to see the accounts you own and the ones you were invited to."
                : "Connect an agent, or ask an account owner to invite you."}
            </p>

            {signedOut ? (
              <Button className="mt-4" onClick={session.openAuth}>
                Sign in
              </Button>
            ) : null}
          </div>
        ) : (
          <AgentsExplorer
            loading={poolsQuery.isPending}
            currentUsername={session.user?.username ?? null}
            onResetCredits={(poolId) =>
              resetCreditsMutation.mutateAsync(poolId)
            }
            pools={poolsQuery.data ?? []}
          />
        )}
      </Flex>
    </section>
  );
}
