import { LogIn, LogOut } from "lucide-react";

import Flex from "@/components/ui/flex";
import WorkspaceShellAvatar from "./workspace-shell-avatar";
import WorkspaceShellNotifications from "./workspace-shell-notifications";
import { Button } from "@/components/ui/button";
import { Popover, PopoverAnchor } from "@/components/ui/popover";

import { useWorkspaceSession } from "./workspace-shell-session-context";

interface WorkspaceShellAccountProps {
  onNavigate?: () => void;
}

export default function WorkspaceShellAccount({
  onNavigate,
}: WorkspaceShellAccountProps) {
  const session = useWorkspaceSession();

  function openAuth() {
    onNavigate?.();
    session.openAuth();
  }

  if (session.user) {
    return (
      <Popover>
        <PopoverAnchor asChild>
          <Flex className="mt-6 justify-between rounded-xl border border-zinc-200 bg-zinc-50 p-2.5">
            <Flex className="min-w-0 gap-2">
              <WorkspaceShellAvatar user={session.user} />

              <div className="min-w-0">
                <p className="truncate text-xs font-semibold">
                  {session.user.username}
                </p>
                <p className="text-[10px] text-muted-foreground">Signed in</p>
              </div>
            </Flex>

            <Flex className="shrink-0 items-center gap-0.5">
              <WorkspaceShellNotifications onNavigate={onNavigate} />

              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                onClick={() => void session.signOut()}
                aria-label="Log out"
              >
                <LogOut aria-hidden="true" />
              </Button>
            </Flex>
          </Flex>
        </PopoverAnchor>
      </Popover>
    );
  }

  return (
    <Button
      type="button"
      variant="outline"
      className="w-full h-10"
      disabled={session.status === "loading"}
      onClick={openAuth}
    >
      <LogIn aria-hidden="true" data-icon="inline-start" />
      {session.status === "loading" ? "Checking session…" : "Login"}
    </Button>
  );
}
