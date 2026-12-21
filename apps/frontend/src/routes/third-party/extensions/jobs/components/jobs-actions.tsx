import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useRef } from "react";
import { toast } from "sonner";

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
} from "@/services/jobs/jobs-types";
import {
  JobsFileError,
  parseJobsFile,
} from "@/routes/third-party/extensions/jobs/utils/utils.jobs-import";

/** A jobs file of a full run is a few MB; this is far more than a real one. */
const MAX_FILE_BYTES = 20 * 1024 * 1024;

/** Why the button does nothing for this visitor, or null when it works for them. */
function whyNot(status: WorkspaceSessionStatus, isOwner: boolean) {
  if (status === "loading") return "Checking your session…";

  if (status === "guest") return "Log in to import jobs.";

  return isOwner ? null : "Only the owner can import jobs.";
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
 * The owner's Import button: add the jobs.csv or jobs.json of a run on their own computer. The
 * API checks who is asking, so for anyone else the button only says why it does nothing.
 */
export default function JobsActions() {
  const session = useWorkspaceSession();
  const queryClient = useQueryClient();
  const fileInput = useRef<HTMLInputElement>(null);
  const isOwner = session.user?.username === JOBS_OWNER_USERNAME;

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

  const importWhy = whyNot(session.status, isOwner);

  return (
    <Flex className="shrink-0 items-center gap-2">
      <Tooltip>
        <TooltipTrigger asChild>
          <Button
            variant="outline"
            className="h-10 gap-2 rounded-xl px-3.5 aria-disabled:cursor-not-allowed aria-disabled:opacity-50"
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
