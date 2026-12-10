import type { ReactNode } from "react";

import CopyCommand from "@/components/copy-command";
import { catalogService } from "@/services/catalog/catalog-service";

function Card({
  children,
  icon,
  name,
  note,
}: {
  children: ReactNode;
  icon: ReactNode;
  name: string;
  note: string;
}) {
  return (
    <div className="grid content-start gap-3 rounded-2xl border border-slate-200 bg-white/80 p-5 shadow-xs">
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="grid size-10 place-items-center rounded-xl bg-slate-900 text-white"
        >
          {icon}
        </span>

        <div>
          <h3 className="text-base font-semibold">{name}</h3>
          <p className="text-xs text-muted-foreground">{note}</p>
        </div>
      </div>

      {children}
    </div>
  );
}

const APPLE_MARK =
  "M16.4 12.6c0-2.3 1.9-3.4 2-3.5-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9-.7 0-1.9-.8-3.1-.8-1.6 0-3 .9-3.8 2.3-1.6 2.8-.4 7 1.2 9.3.8 1.1 1.7 2.4 2.9 2.3 1.2 0 1.6-.8 3-.8s1.8.8 3 .7c1.3 0 2.1-1.1 2.8-2.2.9-1.3 1.2-2.5 1.3-2.6-.1 0-2.4-.9-2.4-3.8zM14.2 5.8c.6-.8 1.1-1.9.9-3-.9 0-2.1.6-2.7 1.4-.6.7-1.1 1.8-1 2.9 1.1.1 2.2-.5 2.8-1.3z";
const WINDOWS_MARK =
  "M3 5.6 10.5 4.6v6.9H3zM11.5 4.4 21 3v8.5h-9.5zM3 12.5h7.5v6.9L3 18.4zM11.5 12.5H21V21l-9.5-1.3z";

function Mark({ path }: { path: string }) {
  return (
    <svg
      aria-hidden="true"
      fill="currentColor"
      height="24"
      viewBox="0 0 24 24"
      width="24"
    >
      <path d={path} />
    </svg>
  );
}

/**
 * How to put the app on a computer: one command for each system. The app is
 * built (macOS) or set up (Windows) on the machine it runs on, so neither is a
 * download that the system blocks as a program from the internet.
 */
export default function AutoGplxInstall({
  siteOrigin,
}: {
  siteOrigin: string;
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card
        icon={<Mark path={APPLE_MARK} />}
        name="macOS"
        note="One command, in the Terminal"
      >
        <CopyCommand
          command={`curl -fsSL ${catalogService.autoGplxInstallerUrl(siteOrigin)} | bash -s -- --url=${siteOrigin}`}
        />

        <p className="text-xs text-muted-foreground">
          Needs the Xcode Command Line Tools (
          <code>xcode-select --install</code>).
        </p>
      </Card>

      <Card
        icon={<Mark path={WINDOWS_MARK} />}
        name="Windows"
        note="One command, in PowerShell"
      >
        <CopyCommand
          command={`& ([scriptblock]::Create((irm ${catalogService.autoGplxWindowsInstallerUrl(siteOrigin)}))) -Url ${siteOrigin}`}
          prompt=">"
        />

        <p className="text-xs text-muted-foreground">
          Needs Windows 10 or newer. winget installs Python 3.10 or newer when
          it is missing.
        </p>
      </Card>
    </div>
  );
}
