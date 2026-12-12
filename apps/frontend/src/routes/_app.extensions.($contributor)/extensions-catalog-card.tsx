import {
  ArrowRight,
  Briefcase,
  MousePointerClick,
  Puzzle,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router";

import CatalogueCardOwner from "@/components/catalogue-card-owner";
import Center from "@/components/ui/center";
import Flex from "@/components/ui/flex";
import type { Extension } from "@/services/extensions/extensions-service";

const extensionIcons: Record<string, LucideIcon> = {
  "auto-gplx": MousePointerClick,
  jobs: Briefcase,
};

interface ExtensionsCatalogCardProps {
  extension: Extension;
}

/** One extension, which opens the page of its own. */
export default function ExtensionsCatalogCard({
  extension,
}: ExtensionsCatalogCardProps) {
  const ExtensionIcon = extensionIcons[extension.id] ?? Puzzle;

  return (
    <li>
      <Link
        to={extension.href}
        className="group flex size-full flex-col rounded-2xl border border-slate-200/90 bg-card p-4 text-left shadow-xs transition-all hover:border-indigo-300 hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
      >
        <Flex className="items-center justify-between">
          <Center className="size-10 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 shadow-xs">
            <ExtensionIcon aria-hidden="true" className="size-5" />
          </Center>

          <ArrowRight
            aria-hidden="true"
            className="size-4 text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:text-indigo-500"
          />
        </Flex>

        <h3 className="mt-4 font-bold text-sm tracking-tight transition-colors group-hover:text-indigo-600">
          {extension.title.toUpperCase()}
        </h3>

        <p className="mt-0.5 line-clamp-2 text-muted-foreground text-xs">
          {extension.summary}
        </p>

        <CatalogueCardOwner contributor={extension.contributor} />
      </Link>
    </li>
  );
}
