import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Upload } from "lucide-react";
import { useEffect, useRef } from "react";
import { toast } from "sonner";
import { tv } from "tailwind-variants";

import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  useWorkspaceSession,
  type WorkspaceSessionStatus,
} from "@/components/workspace-shell/workspace-shell-session-context";
import { jobsService } from "@/services/jobs/jobs-service";
import {
  JOBS_OWNER_USERNAME,
  type JobImportResult,
  type JobScan,
} from "@/services/jobs/jobs-types";
import { agoLabel } from "@/utils/utils.jobs-format";
import { JobsFileError, parseJobsFile } from "@/utils/utils.jobs-import";

/** How often the page asks how a scan is going while one waits or runs. */
const SCAN_POLL_MS = 5_000;
/** A jobs file of a full run is a few MB; this is far more than a real one. */
const MAX_FILE_BYTES = 20 * 1024 * 1024;

const action = tv({
  base: "h-10 gap-2 rounded-xl px-3.5 aria-disabled:cursor-not-allowed aria-disabled:opacity-50",
});

const spinner = tv({
  variants: { spinning: { true: "animate-spin" } },
});

/** Why a button does nothing for this visitor, or null when it works for them. */
function whyNot(
  status: WorkspaceSessionStatus,
  isOwner: boolean,
  doing: string,
) {
  if (status === "loading") return "Checking your session…";

  if (status === "guest") return `Log in to ${doing}.`;

  return isOwner ? null : `Only the owner can ${doing}.`;
}

function minutesUntil(iso: string) {
  return Math.max(
    1,
    Math.ceil((new Date(iso).getTime() - Date.now()) / 60_000),
  );
}

/** Whether the button must still rest after the last press. */
function isResting(scan: JobScan | undefined) {
  return (
    scan?.state === "idle" &&
    scan.nextManualAt !== null &&
    new Date(scan.nextManualAt).getTime() > Date.now()
  );
}

function scanHint(scan: JobScan | undefined, starting: boolean) {
  if (starting) return "Asking for a scan…";

  if (scan?.state === "requested") {
    return "Scan requested. The crawler looks for requests every 5 minutes, then reads every source.";
  }

  if (scan?.state === "running") {
    const since = agoLabel(scan.startedAt);

    return scan.kind === "hourly"
      ? `The hourly scan is running (started ${since}).`
      : `Scanning every source (started ${since}).`;
  }

  if (scan && isResting(scan) && scan.nextManualAt) {
    return `Scanned a moment ago. Try again in ${minutesUntil(scan.nextManualAt)} min.`;
  }

  return "Scan every source now. The hourly scan still comes at its own time.";
}

function importedMessage(result: JobImportResult) {
  const parts = [
    `${result.added} new`,
    `${result.updated} already listed, refreshed`,
  ];

  if (result.skipped > 0) parts.push(`${result.skipped} left out`);

  return parts.join(" · ");
}

/**
 * The owner's two buttons: import the jobs.csv or jobs.json of a run on their own computer, and
 * scan every source now. The API checks who is asking, so for anyone else the buttons only say
 * why they do nothing.
 */
export default function JobsActions() {
  const session = useWorkspaceSession();
  const queryClient = useQueryClient();
  const fileInput = useRef<HTMLInputElement>(null);
  const wasScanning = useRef(false);
  const isOwner = session.user?.username === JOBS_OWNER_USERNAME;
  const scanKey = [...jobsService.queryKey, "scan"] as const;

  const scan = useQuery({
    enabled: isOwner,
    queryFn: () => jobsService.scan(),
    queryKey: scanKey,
    refetchInterval: (query) =>
      query.state.data && query.state.data.state !== "idle"
        ? SCAN_POLL_MS
        : false,
  });

  const startScan = useMutation({
    mutationFn: () => jobsService.startScan(),
    onError: (error) => {
      toast.error(error.message);
      void scan.refetch();
    },
    onSuccess: (started) => {
      queryClient.setQueryData(scanKey, started);
      toast.success("Scan requested", {
        description: "The crawler starts it within 5 minutes.",
      });
    },
  });

  const importFile = useMutation({
    mutationFn: async (file: File) => {
      if (file.size > MAX_FILE_BYTES) {
        throw new JobsFileError("This file is larger than 20 MB.");
      }

      const parsed = parseJobsFile(file.name, await file.text());
      const result = await jobsService.importJobs(parsed.rows);

      return { ...result, skipped: result.skipped + parsed.skipped };
    },
    onError: (error) => toast.error(error.message),
    onSuccess: (result) => {
      toast.success(`Imported ${result.added + result.updated} jobs`, {
        description: importedMessage(result),
      });
      void queryClient.invalidateQueries({ queryKey: jobsService.queryKey });
    },
  });

  // When the scan that was waiting or running is over, the list is new: say so and load it.
  const scanState = scan.data?.state;
  useEffect(() => {
    if (scanState === undefined) return;

    const scanning = scanState !== "idle";

    if (wasScanning.current && !scanning) {
      toast.success("Scan finished", {
        description: "The list shows what it read.",
      });
      void queryClient.invalidateQueries({ queryKey: jobsService.queryKey });
    }

    wasScanning.current = scanning;
  }, [queryClient, scanState]);

  const importWhy = whyNot(session.status, isOwner, "import jobs");
  const scanWhy = whyNot(session.status, isOwner, "scan jobs");
  const scanning = scanState !== undefined && scanState !== "idle";
  const scanBlocked =
    scanWhy !== null || scanning || startScan.isPending || isResting(scan.data);

  return (
    <Flex className="shrink-0 items-center gap-2">
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="outline"
            className={action()}
            aria-disabled={importWhy !== null || importFile.isPending}
            onClick={() => {
              if (session.status === "guest") session.openAuth();
              else if (importWhy === null && !importFile.isPending) {
                fileInput.current?.click();
              }
            }}
          >
            <Upload aria-hidden="true" />

            <span className="sr-only sm:not-sr-only">
              {importFile.isPending ? "Importing…" : "Import"}
            </span>
          </Button>
        </TooltipTrigger>

        <TooltipContent side="bottom">
          {importWhy ??
            (importFile.isPending
              ? "Importing the file…"
              : "Add the jobs of a jobs.csv or jobs.json from your own run. A job that is already listed is refreshed, not added twice.")}
        </TooltipContent>
      </Tooltip>

      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            className={action()}
            aria-disabled={scanBlocked}
            onClick={() => {
              if (session.status === "guest") session.openAuth();
              else if (!scanBlocked) startScan.mutate();
            }}
          >
            <RefreshCw
              aria-hidden="true"
              className={spinner({ spinning: scanning || startScan.isPending })}
            />

            <span className="sr-only sm:not-sr-only">
              {scanState === "running"
                ? "Scanning…"
                : scanState === "requested"
                  ? "Requested"
                  : "Scan"}
            </span>
          </Button>
        </TooltipTrigger>

        <TooltipContent side="bottom">
          {scanWhy ?? scanHint(scan.data, startScan.isPending)}
        </TooltipContent>
      </Tooltip>

      <input
        ref={fileInput}
        type="file"
        accept=".csv,.json,text/csv,application/json"
        className="hidden"
        aria-label="Jobs file to import"
        onChange={(event) => {
          const file = event.target.files?.[0];

          event.target.value = "";

          if (file) importFile.mutate(file);
        }}
      />
    </Flex>
  );
}
