import { useState } from "react";
import { Download, GitPullRequest } from "lucide-react";

import CatalogueFiles from "@/components/catalogue-files";
import CatalogueSection from "@/components/catalogue-section";
import CopyCommand from "@/components/copy-command";
import Flex from "@/components/ui/flex";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import useSiteOrigin from "@/hooks/use-site-origin";
import {
  catalogService,
  GITHUB_REPOSITORY_URL,
} from "@/services/catalog/catalog-service";
import type { CatalogCollection } from "@/services/catalog/catalog-types";

import ToolsCatalogDownloadReel from "./tools-catalog-download-reel";
import ToolsCatalogEdgeTts from "./tools-catalog-edge-tts";
import ToolsCatalogJobCrawler from "./tools-catalog-job-crawler";
import ToolsCatalogToolUsage from "./tools-catalog-tool-usage";
import ToolsCatalogVosk from "./tools-catalog-vosk";

/** Collections whose sheet shows how to install them. */
const INSTALL_USAGE_IDS = ["gateway", "memory"];

interface ToolsCatalogCollectionDetailProps {
  collection: CatalogCollection | null;
  onOpenChange: (open: boolean) => void;
}

function usageSectionLabel(collection: CatalogCollection) {
  if (collection.id === "download-reel") return "How to download";
  if (collection.id === "gateway") return "How to install and use";
  if (collection.id === "edge-tts") return "How to use via API";
  if (collection.id === "memory") return "How to run";
  return "How to install";
}

/** One sheet for a whole functional collection instead of one per source file. */
export default function ToolsCatalogCollectionDetail({
  collection,
  onOpenChange,
}: ToolsCatalogCollectionDetailProps) {
  const siteOrigin = useSiteOrigin();
  const [shown, setShown] = useState(collection);

  if (collection && collection !== shown) setShown(collection);

  if (!shown) {
    return <Sheet open={false} onOpenChange={onOpenChange} />;
  }

  const archive = catalogService.collectionArchive(shown);
  const files = catalogService.collectionFiles(shown);

  return (
    <Sheet open={collection !== null} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="flex w-full flex-col gap-0 p-0 data-[side=right]:md:max-w-160"
      >
        <SheetHeader className="border-b border-zinc-100 bg-zinc-50/50 px-6 py-5 pr-14">
          <SheetTitle className="text-xl font-bold tracking-tight">
            {shown.label}
          </SheetTitle>

          <SheetDescription className="mt-1 text-sm/relaxed">
            {shown.summary}
          </SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          <CatalogueSection label="Introduction">
            <p className="text-zinc-600 text-sm/relaxed">{shown.summary}</p>
          </CatalogueSection>

          <CatalogueSection
            label={`Files (${files.length})`}
            action={
              <a
                href={archive.url}
                download={archive.name}
                className="flex shrink-0 items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 font-mono text-[11px] font-medium text-white transition-colors hover:bg-zinc-800 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
              >
                <Download aria-hidden="true" className="size-3.5" />
                Download all
              </a>
            }
          >
            <CatalogueFiles files={files} />
          </CatalogueSection>

          {shown.id === "edge-tts" ? (
            <>
              <CatalogueSection label={usageSectionLabel(shown)}>
                <ToolsCatalogToolUsage collection={shown} />
              </CatalogueSection>

              <CatalogueSection label="TEXT TO AUDIO">
                <ToolsCatalogEdgeTts />
              </CatalogueSection>
            </>
          ) : shown.id === "vosk" ? (
            <CatalogueSection label="AUDIO TO TEXT">
              <ToolsCatalogVosk />
            </CatalogueSection>
          ) : shown.id === "download-reel" ? (
            <>
              <CatalogueSection label="How to use via API">
                <ToolsCatalogToolUsage collection={shown} />
              </CatalogueSection>

              <CatalogueSection label="Download Reel">
                <ToolsCatalogDownloadReel />
              </CatalogueSection>
            </>
          ) : shown.id === "job-crawler" ? (
            <CatalogueSection label="Build your command">
              <ToolsCatalogJobCrawler />
            </CatalogueSection>
          ) : shown.id === "link-skills" ? (
            <>
              <CatalogueSection label={usageSectionLabel(shown)}>
                <ToolsCatalogToolUsage collection={shown} />
              </CatalogueSection>

              <CatalogueSection label="How to uninstall">
                <div className="ml-2">
                  <CopyCommand
                    command={`curl -fsSL ${catalogService.linkSkillsScriptUrl("unlink.sh", siteOrigin)} | bash -s -- frontend-convention`}
                  />
                </div>
              </CatalogueSection>
            </>
          ) : INSTALL_USAGE_IDS.includes(shown.id) ? (
            <CatalogueSection label={usageSectionLabel(shown)}>
              <ToolsCatalogToolUsage collection={shown} />
            </CatalogueSection>
          ) : null}
        </div>

        <Flex className="items-center gap-2 flex-wrap border-t border-zinc-100 bg-zinc-50/50 px-6 py-4 text-xs text-muted-foreground">
          <a
            href={GITHUB_REPOSITORY_URL}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1.5 font-mono text-[11px] text-indigo-600 hover:underline"
          >
            <GitPullRequest aria-hidden="true" className="size-3.5" />
            Contribute one of your own
          </a>
        </Flex>
      </SheetContent>
    </Sheet>
  );
}
