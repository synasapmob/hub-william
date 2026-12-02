import { useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import { tv } from "tailwind-variants";

import CopyBlock from "@/components/copy-block";
import CopyCommand from "@/components/copy-command";
import Flex from "@/components/ui/flex";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { catalogService } from "@/services/catalog/catalog-service";
import type { CatalogCollection } from "@/services/catalog/catalog-types";
import {
  GATEWAY_KEY_PLACEHOLDER,
  gatewayAgentConfigs,
  gatewayInstallCommand,
  resolveGatewayOrigin,
} from "@/utils/utils.gateway-config";
import { openCodeInstallCommand } from "@/utils/utils.opencode-config";
import { ompInstallCommand } from "@/utils/utils.omp-config";
import useSiteOrigin from "@/utils/utils.site-origin";

const toolUsage = tv({
  slots: {
    container: "ml-2 space-y-5",
    section: "space-y-2",
    label:
      "font-mono text-[10px] font-semibold tracking-wider text-zinc-500 uppercase",
    description: "text-zinc-600 text-sm/relaxed",
  },
});

const manualOption = tv({
  base: "flex w-full items-center justify-between gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden",
  variants: {
    selected: {
      true: "bg-slate-100 font-medium text-foreground",
      false: "text-muted-foreground hover:bg-slate-50 hover:text-foreground",
    },
  },
});

interface ToolsCatalogToolUsageProps {
  collection: CatalogCollection;
}

function gatewayCommand(origin: string) {
  return gatewayInstallCommand({
    gatewayOrigin: resolveGatewayOrigin(origin),
    installerUrl: catalogService.gatewayInstallerUrl(origin),
  });
}

function openCodeCommand(origin: string) {
  return openCodeInstallCommand({
    gatewayOrigin: resolveGatewayOrigin(origin),
    installerUrl: catalogService.openCodeInstallerUrl(origin),
    includeKey: true,
  });
}

function ompCommand(origin: string) {
  return ompInstallCommand({
    gatewayOrigin: resolveGatewayOrigin(origin),
    installerUrl: catalogService.ompInstallerUrl(origin),
    includeKey: true,
  });
}

function GatewayToolUsage({ siteOrigin }: { siteOrigin: string }) {
  const { container, section, label, description } = toolUsage();
  const configs = gatewayAgentConfigs(resolveGatewayOrigin(siteOrigin));
  const [selectedAgent, setSelectedAgent] = useState(configs[0]?.agent);
  const [open, setOpen] = useState(false);

  const activeConfig =
    configs.find((config) => config.agent === selectedAgent) ?? configs[0];

  return (
    <div className={container()}>
      <div className={section()}>
        <p className={label()}>Interactive install</p>

        <p className={description()}>
          Auto-detects Codex, Claude Code, Antigravity, Grok, OpenCode, and OMP
          and asks for your Hub key in a hidden prompt. Space toggles clients,
          Left/Right switches install or uninstall, A selects all, Enter
          applies, and Escape exits without changes.
        </p>

        <CopyCommand command={gatewayCommand(siteOrigin)} />
      </div>

      {activeConfig ? (
        <div className={section()}>
          <Flex className="items-center justify-between gap-3">
            <p className={label()}>Manual config</p>

            <Popover open={open} onOpenChange={setOpen}>
              <PopoverTrigger asChild>
                <button
                  type="button"
                  className="flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-2.5 py-1 font-mono text-[11px] font-semibold tracking-wider text-zinc-700 uppercase transition-colors hover:bg-zinc-50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
                >
                  {activeConfig.label}
                  <ChevronDown aria-hidden="true" className="size-3.5" />
                </button>
              </PopoverTrigger>

              <PopoverContent align="end" className="w-64 p-1.5">
                {configs.map((config) => {
                  const selected = config.agent === activeConfig.agent;

                  return (
                    <button
                      type="button"
                      key={config.agent}
                      onClick={() => {
                        setSelectedAgent(config.agent);
                        setOpen(false);
                      }}
                      className={manualOption({ selected })}
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-mono text-xs uppercase">
                          {config.label}
                        </span>

                        <span className="block truncate font-mono text-[10px] text-muted-foreground">
                          {config.path}
                        </span>
                      </span>

                      {selected ? (
                        <Check
                          aria-hidden="true"
                          className="size-3.5 shrink-0 text-indigo-600"
                        />
                      ) : null}
                    </button>
                  );
                })}
              </PopoverContent>
            </Popover>
          </Flex>

          <p className={description()}>
            Already have a gateway key? Paste the block below into your agent
            file, replacing <code>{GATEWAY_KEY_PLACEHOLDER}</code>, then restart
            the CLI.
          </p>

          <p className={description()}>
            <code>{activeConfig.path}</code> · {activeConfig.protocol}
          </p>

          <CopyBlock source={activeConfig.source} />
        </div>
      ) : null}
    </div>
  );
}

/** Install commands, and for the gateway the config those commands write. */
export default function ToolsCatalogToolUsage({
  collection,
}: ToolsCatalogToolUsageProps) {
  const { container, section, label, description } = toolUsage();
  const siteOrigin = useSiteOrigin();

  if (collection.id === "edge-tts") {
    return (
      <div className={container()}>
        <div className={section()}>
          <p className={description()}>
            Call the TTS endpoint directly from terminal scripts, backend
            services, or coding agents to generate <code>.mp3</code> files
            without opening the UI.
          </p>

          <CopyCommand
            command={`curl -X POST '${siteOrigin}/api/tts' -H 'Content-Type: application/json' -d '{"text":"Hello world","voice":"en-US-AriaNeural"}' -o speech.mp3`}
          />
        </div>
      </div>
    );
  }

  if (collection.id === "download-reel") {
    return (
      <div className={container()}>
        <div className={section()}>
          <p className={description()}>
            Download public videos directly from terminal scripts, backend
            services, or coding agents using one shell command without opening
            the UI.
          </p>

          <CopyCommand
            command={`curl -fsSL ${catalogService.downloadReelScriptUrl(siteOrigin)} | bash -s -- --platform=tiktok --url='REEL_URL'`}
          />
        </div>
      </div>
    );
  }

  if (collection.id === "skills") {
    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>Use the skills</p>

          <p className={description()}>
            Download all, unzip it, copy each skill folder from{" "}
            <code>contributors/synasapmob/tools/skills/</code> into{" "}
            <code>~/.agents/skills</code>, and copy <code>rules/AGENTS.md</code>{" "}
            to <code>~/.agents/AGENTS.md</code>.
          </p>
        </div>

        <div className={section()}>
          <p className={description()}>
            Prefer a command? Link skills copies and links them for you, from
            Hub William or from this zip.
          </p>
        </div>
      </div>
    );
  }

  if (collection.id === "link-skills") {
    const linkCommand = `curl -fsSL ${catalogService.linkSkillsScriptUrl("link.sh", siteOrigin)} | bash`;

    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>1. From Hub William</p>

          <p className={description()}>
            Fetches the skills from Hub William. Use it only if you trust it.
          </p>

          <CopyCommand command={linkCommand} />
        </div>

        <div className={section()}>
          <p className={label()}>2. From your own copy</p>

          <p className={description()}>
            Point it at the Skills zip you downloaded, or the folder you
            unzipped it into. Nothing is fetched.
          </p>

          <CopyCommand
            command={`${linkCommand} -s -- --path=~/Downloads/skills.zip`}
          />
        </div>
      </div>
    );
  }

  if (collection.id === "memory") {
    const runCommand = `curl -fsSL ${catalogService.memoryScriptUrl(siteOrigin)} | python3`;

    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>1. Browse your agents' memory</p>

          <p className={description()}>
            Opens a terminal browser with a memory tab (what your agents save
            themselves), a rules tab (the instruction files and skills you
            write, such as CLAUDE.md, AGENTS.md and SKILL.md) and a disk tab (a
            read-only check of Downloads, Documents, Applications, agent folders
            and login items for risky files). Press 1, 2 or 3 to switch tabs,
            Right to open a folder or read a file, and D on the memory and rules
            tabs to move what the cursor is on to the Trash after a preview.
            Nothing is deleted for good. The disk tab gives reasons, never a
            verdict, and runs no file. Needs Python 3.9 or newer on macOS or
            Linux.
          </p>

          <CopyCommand command={runCommand} />
        </div>

        <div className={section()}>
          <p className={label()}>2. Print the table only</p>

          <p className={description()}>
            For scripts, or when there is no terminal. Nothing is changed. Add
            --tab=rules or --tab=disk to print another tab.
          </p>

          <CopyCommand command={`${runCommand} - --list`} />
        </div>
      </div>
    );
  }

  if (collection.id === "gateway") {
    return <GatewayToolUsage siteOrigin={siteOrigin} />;
  }

  if (collection.id === "opencode") {
    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>Pass a key explicitly</p>

          <p className={description()}>
            Replace <code>{GATEWAY_KEY_PLACEHOLDER}</code> before running this
            command. A key passed on the command line may remain in shell
            history.
          </p>

          <CopyCommand command={openCodeCommand(siteOrigin)} />
        </div>

        <div className={section()}>
          <p className={label()}>Use in OpenCode</p>

          <p className={description()}>
            Start <code>opencode</code>, use <code>/models</code> to switch
            provider or model, and use the native <code>/variants</code> picker
            for reasoning effort. Supported models default to medium effort. AGY
            models whose effort is part of the model ID stay selectable in{" "}
            <code>/models</code>.
          </p>
        </div>

        <div className={section()}>
          <p className={description()}>
            Upstream provider credentials stay encrypted on Hub William.
          </p>
        </div>
      </div>
    );
  }

  if (collection.id === "omp") {
    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>Pass a key explicitly</p>

          <p className={description()}>
            Replace <code>{GATEWAY_KEY_PLACEHOLDER}</code> before running this
            command. A key passed on the command line may remain in shell
            history.
          </p>

          <CopyCommand command={ompCommand(siteOrigin)} />
        </div>

        <div className={section()}>
          <p className={label()}>Use in OMP</p>

          <p className={description()}>
            Start <code>omp</code> and use <code>/model</code> to switch between
            the installed Hub providers and models. Re-run the command when a
            connected provider&rsquo;s live catalogue changes.
          </p>
        </div>

        <div className={section()}>
          <p className={description()}>
            The installer preserves providers outside its marked block and keeps
            upstream credentials encrypted on Hub William.
          </p>
        </div>
      </div>
    );
  }

  return null;
}
