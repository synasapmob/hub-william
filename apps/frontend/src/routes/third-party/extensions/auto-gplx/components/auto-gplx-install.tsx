import CopyCommand from "@/components/copy-command";
import { Button } from "@/components/ui/button";
import Flex from "@/components/ui/flex";
import { catalogService } from "@/services/catalog/catalog-service";

const APPLE_MARK =
  "M16.4 12.6c0-2.3 1.9-3.4 2-3.5-1.1-1.6-2.8-1.8-3.4-1.8-1.4-.1-2.8.9-3.5.9-.7 0-1.9-.8-3.1-.8-1.6 0-3 .9-3.8 2.3-1.6 2.8-.4 7 1.2 9.3.8 1.1 1.7 2.4 2.9 2.3 1.2 0 1.6-.8 3-.8s1.8.8 3 .7c1.3 0 2.1-1.1 2.8-2.2.9-1.3 1.2-2.5 1.3-2.6-.1 0-2.4-.9-2.4-3.8zM14.2 5.8c.6-.8 1.1-1.9.9-3-.9 0-2.1.6-2.7 1.4-.6.7-1.1 1.8-1 2.9 1.1.1 2.2-.5 2.8-1.3z";
const WINDOWS_MARK =
  "M3 5.6 10.5 4.6v6.9H3zM11.5 4.4 21 3v8.5h-9.5zM3 12.5h7.5v6.9L3 18.4zM11.5 12.5H21V21l-9.5-1.3z";

function Mark({ path }: { path: string }) {
  return (
    <svg
      aria-hidden="true"
      className="size-5"
      fill="currentColor"
      viewBox="0 0 24 24"
    >
      <path d={path} />
    </svg>
  );
}

/** The icon of the app (a pointer on a blue square, as the window draws it) on a soft gradient. */
function Banner() {
  return (
    <div
      aria-hidden="true"
      className="grid min-h-48 place-items-center bg-linear-to-br from-blue-500/25 via-violet-400/20 to-sky-300/25 lg:min-h-80"
    >
      <div className="grid justify-items-center gap-4">
        <svg className="size-24 drop-shadow-xl" viewBox="0 0 100 100">
          <rect fill="#2f81f7" height="100" rx="22.4" width="100" />
          <polygon
            fill="#fff"
            points="30,17 30,79 45,65 55,85 65,80 55,61 75,61"
          />
        </svg>

        <span className="text-2xl font-bold tracking-tight">Auto GPLX</span>
      </div>
    </div>
  );
}

/**
 * How to put the app on a computer, for both systems at once: a download on
 * Windows, and on macOS one command, which downloads the app already built (what
 * curl downloads has no download flag, so the system does not block it as a
 * program from the internet).
 */
export default function AutoGplxInstall({
  siteOrigin,
}: {
  siteOrigin: string;
}) {
  return (
    <section
      aria-labelledby="download-title"
      className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white/80 shadow-xs lg:grid-cols-[2fr_3fr]"
    >
      <Banner />

      <div className="grid content-center gap-6 p-6 sm:p-10">
        <h2
          id="download-title"
          className="font-bold tracking-tight text-4xl/tight"
        >
          <span className="block">Download</span>{" "}
          <span className="block">Application</span>{" "}
          <span className="block">for desktop</span>
        </h2>

        <Button asChild size="lg" className="h-11 w-fit px-6 text-base">
          <a href={catalogService.autoGplxWindowsDownloadUrl()}>
            <Mark path={WINDOWS_MARK} />
            Download for Windows
          </a>
        </Button>

        <div className="space-y-2">
          <Flex className="items-center gap-2 font-medium">
            <Mark path={APPLE_MARK} />
            Download for macOS
          </Flex>

          <CopyCommand
            command={`curl -fsSL ${catalogService.autoGplxInstallerUrl(siteOrigin)} | bash`}
          />
        </div>
      </div>
    </section>
  );
}
