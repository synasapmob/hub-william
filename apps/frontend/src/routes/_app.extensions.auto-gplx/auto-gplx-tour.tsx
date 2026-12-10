import { Crosshair, Keyboard, MousePointer2 } from "lucide-react";
import type { ReactNode } from "react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import AutoGplxSimulator from "./auto-gplx-simulator";
import { SIM_TABS, type SimOs, type SimTab } from "./auto-gplx-timeline";

const TAB_INFO: Record<
  SimTab,
  { icon: ReactNode; title: string; about: string }
> = {
  click: {
    about:
      "One spot, one timer. Save a position and click it on a timer or non-stop.",
    icon: <MousePointer2 aria-hidden="true" />,
    title: "Click",
  },
  keyboard: {
    about:
      "Steps that press keys. Each step presses its key a number of times, then Done.",
    icon: <Keyboard aria-hidden="true" />,
    title: "Keyboard",
  },
  pointer: {
    about: "Steps that click positions, for the places that take no keys.",
    icon: <Crosshair aria-hidden="true" />,
    title: "Pointer",
  },
};

const LEGEND = [
  ["bg-[#8b93a1]", "Silver: made so far (0 / 100)"],
  ["bg-[#ea6a00]", "Orange: the step under way"],
  ["bg-[#007bff]", "Blue: a click or a key just landed"],
] as const;

interface AutoGplxTourProps {
  tab: SimTab;
  os: SimOs;
  onTabChange: (tab: SimTab) => void;
  onOsChange: (os: SimOs) => void;
}

/** The three tabs of the app, one beside the player that shows what each does. */
export default function AutoGplxTour({
  onOsChange,
  onTabChange,
  os,
  tab,
}: AutoGplxTourProps) {
  return (
    <Tabs
      value={tab}
      orientation="vertical"
      onValueChange={(value) => onTabChange(value as SimTab)}
      className="gap-4 max-lg:flex-col lg:flex-row"
    >
      <div className="flex flex-col gap-3 lg:w-72 lg:shrink-0">
        <TabsList
          aria-label="Tabs of the app"
          className="h-auto w-full gap-2 bg-transparent p-0 max-lg:flex-row lg:flex-col"
        >
          {SIM_TABS.map((name) => (
            <TabsTrigger
              key={name}
              value={name}
              className="group h-auto flex-1 items-start justify-start gap-3 rounded-2xl max-lg:justify-center max-lg:p-2.5 max-lg:text-center border-slate-200 bg-white/80 p-3.5 text-left whitespace-normal text-foreground shadow-xs transition-all hover:bg-white data-[state=active]:border-blue-300 data-[state=active]:bg-white data-[state=active]:shadow-md data-[state=active]:ring-2 data-[state=active]:ring-blue-500/30 lg:flex-none lg:data-[state=active]:translate-x-1"
            >
              <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-600 max-lg:hidden group-data-[state=active]:bg-blue-600 group-data-[state=active]:text-white [&_svg]:size-5">
                {TAB_INFO[name].icon}
              </span>

              <span className="grid gap-0.5">
                <span className="text-base font-semibold max-lg:text-sm">
                  {TAB_INFO[name].title}
                </span>
                <span className="text-[13px] leading-snug font-normal text-muted-foreground max-lg:hidden">
                  {TAB_INFO[name].about}
                </span>
              </span>
            </TabsTrigger>
          ))}
        </TabsList>

        <ul className="mt-auto grid gap-1.5 rounded-2xl border border-dashed border-slate-300 px-3.5 py-3 text-xs text-muted-foreground max-lg:hidden">
          {LEGEND.map(([color, text]) => (
            <li key={text} className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className={`size-2.5 rounded-xs ${color}`}
              />
              {text}
            </li>
          ))}
        </ul>
      </div>

      <TabsContent value={tab} className="flex min-w-0 flex-1">
        <AutoGplxSimulator
          key={tab}
          os={os}
          tab={tab}
          onOsChange={onOsChange}
        />
      </TabsContent>
    </Tabs>
  );
}
