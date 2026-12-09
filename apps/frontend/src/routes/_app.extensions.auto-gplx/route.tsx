import { ChevronLeft } from "lucide-react";
import { Link } from "react-router";
import { tv } from "tailwind-variants";

import CopyCommand from "@/components/copy-command";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { catalogService } from "@/services/catalog/catalog-service";
import useSiteOrigin from "@/utils/utils.site-origin";

const page = tv({
  slots: {
    section: "space-y-2",
    label: "text-sm font-medium",
    text: "text-sm text-muted-foreground",
  },
});

/**
 * The Auto GPLX Mac app: what it does, how it looks and the command that
 * builds it on the visitor's own Mac.
 */
export default function ExtensionsAutoGplxRoute() {
  const siteOrigin = useSiteOrigin();
  const { section, label, text } = page();

  return (
    <section
      aria-labelledby="auto-gplx-title"
      className="canvas-grid-dots flex min-h-0 flex-1 flex-col overflow-hidden bg-slate-50"
    >
      <h2 id="auto-gplx-title" className="sr-only">
        Auto GPLX
      </h2>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <header className="space-y-2 px-5 pt-5 pb-4 sm:px-6">
          <Breadcrumb>
            <BreadcrumbList className="font-mono text-xs">
              <BreadcrumbSeparator>
                <ChevronLeft />
              </BreadcrumbSeparator>

              <BreadcrumbItem>
                <BreadcrumbLink asChild>
                  <Link to="/extensions">Extensions</Link>
                </BreadcrumbLink>
              </BreadcrumbItem>

              <BreadcrumbSeparator>
                <ChevronLeft />
              </BreadcrumbSeparator>

              <BreadcrumbItem>
                <BreadcrumbPage className="font-medium">
                  Auto GPLX
                </BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>

          <p className="max-w-xl text-sm text-muted-foreground">
            A Mac app that moves the mouse to a spot you save on your screen and
            clicks it, on a timer or non-stop; presses keys on a schedule you
            set; and rings when the text in a part of your screen changes.
          </p>
        </header>

        <div className="max-w-xl space-y-6 px-5 pb-8 sm:px-6">
          <img
            alt="The Auto GPLX window on its Keyboard tab: a list of steps with the key, what each fires when it begins and how long it lasts, an Add step button, the three click spots with where each clicks, the Press and Navigate delays, the Count and Camera extensions, and the Start keys and Refresh buttons."
            className="w-full rounded-xl border border-slate-200 shadow-sm"
            height={1472}
            src={`${import.meta.env.BASE_URL}assets/auto-gplx-overview.png`}
            width={880}
          />

          <div className={section()}>
            <p className={label()}>Install</p>

            <p className={text()}>
              Builds the app on your Mac, which takes a few minutes the first
              time, and puts it in <code>~/Applications</code>. It needs the
              Xcode Command Line Tools (<code>xcode-select --install</code>).
            </p>

            <CopyCommand
              command={`curl -fsSL ${catalogService.autoGplxInstallerUrl(siteOrigin)} | bash -s -- --url=${siteOrigin}`}
            />
          </div>

          <div className={section()}>
            <p className={label()}>Use it</p>

            <ol className={text({ className: "list-decimal space-y-1 pl-5" })}>
              <li>
                Open Auto GPLX. The first time, macOS asks for the Accessibility
                permission: allow it under System Settings, Privacy &amp;
                Security, Accessibility. OCR asks for the Screen Recording
                permission the same way.
              </li>

              <li>
                Press Save position and click the spot on your screen. The
                window steps aside and comes back with the position.
              </li>

              <li>
                Pick Timer (hh:mm:ss) or Always (milliseconds between clicks),
                then press Start click. Press Esc to stop.
              </li>
            </ol>
          </div>

          <div className={section()}>
            <p className={label()}>Keyboard</p>

            <p className={text()}>
              The Keyboard tab runs a list of steps from the top down. Add a
              step for each key you want (a letter, a number, an arrow...), say
              what it fires when it begins and how long it lasts, and it moves
              on to the next step when the time is up, then starts again from
              the first. A step presses its key and then the right arrow, round
              and round, each after a random delay (Press and Navigate). While
              the keys run, Opt+/, Opt+. and Opt+, click the spots you set under
              Click spots: pick one on the screen or type its coordinates. Opt+/
              also moves to the next step. Count says how many times the arrow
              was pressed, now and then; Refresh starts over from the first
              step. Esc stops.
            </p>
          </div>

          <div className={section()}>
            <p className={label()}>OCR</p>

            <p className={text()}>
              Tick OCR on the Click tab, drag a region of the screen, adjust it
              and press Confirm. It rings when the text in that region changes,
              or when the picture does if you pick Screen. The reading is done
              on your Mac.
            </p>
          </div>

          <div className={section()}>
            <p className={label()}>Your settings</p>

            <p className={text()}>
              The app keeps them in{" "}
              <code>~/Library/Application Support/Auto GPLX/state.json</code>{" "}
              and puts them back when it opens. Delete the file to start from
              scratch.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
