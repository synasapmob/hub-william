import { useState } from "react";
import { Menu, X } from "lucide-react";
import { Link } from "react-router";

import Center from "@/components/ui/center";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";

import WorkspaceShellSidebar from "./workspace-shell-sidebar";

/**
 * The header below `md`, and the drawer it opens. The account and Login are in
 * the drawer only.
 *
 * The drawer opens under the header and is not modal, so the header stays in
 * view and its button both opens and closes it.
 *
 * Whether the drawer is open lives here rather than in the shell: nothing
 * outside this header reads it, and lifting it would make every route render
 * pass through a state change that only a phone can cause.
 */
export default function WorkspaceShellMobile() {
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-card px-4 md:hidden">
      <Link
        to="/"
        onClick={() => setMobileNavigationOpen(false)}
        className="flex items-center gap-1.5 rounded-md text-xs font-bold tracking-wider uppercase transition-colors hover:text-indigo-600 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        <Center className="size-5 rounded bg-zinc-900 font-mono text-[10px] text-white">
          W
        </Center>
        Hub-William
      </Link>

      <Sheet
        modal={false}
        open={mobileNavigationOpen}
        onOpenChange={setMobileNavigationOpen}
      >
        <SheetTrigger asChild>
          {/* The margin lines the icon, not its padding, up with the page. */}
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="-mr-2 size-10"
          >
            {mobileNavigationOpen ? (
              <X aria-hidden="true" className="size-6" />
            ) : (
              <Menu aria-hidden="true" className="size-6" />
            )}
            <span className="sr-only">
              {mobileNavigationOpen ? "Close navigation" : "Open navigation"}
            </span>
          </Button>
        </SheetTrigger>

        {/* Takes the tap that closes the drawer, so it presses nothing on the
            page underneath. */}
        {mobileNavigationOpen ? (
          <div className="fixed inset-x-0 top-14 bottom-0 touch-none bg-black/10" />
        ) : null}

        <SheetContent
          side="left"
          showCloseButton={false}
          className="w-72 max-w-[85vw] p-0 data-[side=left]:top-14 data-[side=left]:h-auto md:hidden"
        >
          <SheetHeader className="sr-only">
            <SheetTitle>Navigation</SheetTitle>
            <SheetDescription>Move between Hub William pages.</SheetDescription>
          </SheetHeader>

          <WorkspaceShellSidebar
            onNavigate={() => setMobileNavigationOpen(false)}
          />
        </SheetContent>
      </Sheet>
    </header>
  );
}
