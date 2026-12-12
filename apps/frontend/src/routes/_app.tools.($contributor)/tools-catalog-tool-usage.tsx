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
    installerUrl: catalogService.gatewayInstallerUrl(origin),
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
          Auto-detects Codex, Claude Code, Antigravity, Grok, OpenCode, and OMP.
          Use Space to toggle clients, Left/Right to switch install or
          uninstall, A for all, Enter to apply (or omit the key argument to
          paste it hidden), and Escape to exit.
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

  if (collection.id === "link-skills") {
    const link = (options = "") =>
      `curl -fsSL ${catalogService.linkSkillsScriptUrl("link.sh", siteOrigin)} | bash${options ? ` -s -- ${options}` : ""}`;

    return (
      <div className={container()}>
        <div className={section()}>
          <p className={label()}>1. Every skill of Hub William</p>

          <p className={description()}>
            Installs the skills of every contributor, and the shared rules. A
            skill is told by its name: if two contributors have one with the
            same name, it stops and installs nothing.
          </p>

          <CopyCommand command={link()} />
        </div>

        <div className={section()}>
          <p className={label()}>2. One skill, or all of a contributor's</p>

          <p className={description()}>
            Ask for a skill as <code>@owner/skill</code>, or for everything a
            contributor has as <code>@owner</code>; everything has its @. It
            stops, with nothing installed, if you name two skills with one name,
            or one that is already installed from another contributor: remove
            that one first with <code>unlink.sh &lt;name&gt;</code>.
          </p>

          <CopyCommand
            command={link(
              "@synasapmob/frontend-convention @oso95/scroll-world",
            )}
          />

          <CopyCommand command={link("@oso95")} />
        </div>

        <div className={section()}>
          <p className={label()}>3. See what there is</p>

          <CopyCommand command={link("--list")} />
        </div>

        <div className={section()}>
          <p className={label()}>4. From your own computer</p>

          <p className={description()}>
            Point it at a <code>SKILL.md</code>, a folder with skills in it, or
            a zip. Each skill needs a <code>name</code> and a{" "}
            <code>description</code> in its front matter, and is installed under
            that name. Nothing is fetched.
          </p>

          <CopyCommand command={link("--path=~/skills/my-skill.md")} />

          <CopyCommand command={link("--path=~/skills")} />
        </div>

        <div className={section()}>
          <p className={label()}>5. Remove one</p>

          <CopyCommand
            command={`curl -fsSL ${catalogService.linkSkillsScriptUrl("unlink.sh", siteOrigin)} | bash -s -- frontend-convention`}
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

  return null;
}
