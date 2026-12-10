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
            clicks it, on a timer or non-stop, and presses keys or clicks
            positions on a schedule you set.
          </p>
        </header>

        <div className="max-w-xl space-y-6 px-5 pb-8 sm:px-6">
          <img
            alt="The Auto GPLX window, light, with its icon and name over centred Click, Keyboard and Pointer tabs, on its Keyboard tab: a list of steps with titles over its columns (Shortcut, Action and Times), the key, what each does when it begins and its Times as the presses made so far in silver and the number to make, an x that removes it, an Add button at the end of the Steps heading, the three clicks, each with what it does, its keys and where it clicks, the Extensions Count and Camera, a small arrow of refreshing beside Shortcut, and the Start Auto button."
            className="w-full rounded-xl border border-slate-200 shadow-sm"
            height={1268}
            src={`${import.meta.env.BASE_URL}assets/auto-gplx-overview.png`}
            width={920}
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
                Security, Accessibility. The app starts working as soon as you
                do.
              </li>

              <li>
                Press Save position and click the spot on your screen. The
                window steps aside and comes back with the position.
              </li>

              <li>
                Pick Timer (hh:mm:ss) or Always (milliseconds between clicks),
                then press Start Auto. Press Esc to stop.
              </li>
            </ol>
          </div>

          <div className={section()}>
            <p className={label()}>Keyboard</p>

            <p className={text()}>
              The Keyboard tab runs a list of steps from the top down. Press +
              Add for each step you want and give it a key (a letter, a number,
              an arrow...), what it does when it begins (none, Retry or
              Practice) and how many times it presses its key. Times reads like
              0 / 100: the presses made so far, in silver and counting up by
              itself, and the number you set (0 keeps the step until you press
              Done). It all goes one click or key at a time, and nothing is
              counted while another waits. Every wait is one of 1.3, 1.6 or 1.9
              seconds, picked at random each time: a step waits and clicks its
              action, waits and presses its key, waits and presses the right
              arrow, and so on again and again. When it has made its presses and
              pressed the arrow of the last, it waits and clicks Done, and the
              next step begins; after the last it is the first again. Under
              Actions, each shortcut has its keys and the spot it clicks: Opt+/
              is Done, Opt+. is Retry and Opt+, is Practice. Press the keys of
              one and then the keys you want instead (with Opt, Shift, Ctrl or
              Cmd), and pick a spot on the screen or type its X and Y. Count
              says how many times the key was pressed, now and then; the arrow
              beside Shortcut starts over from the first step with every count
              at 0. The key of the step under way is always in orange: it is the
              first one before anything runs, it goes down the list while the
              keys run, and it stays where it was when you cancel: Start Auto
              goes on from there, counting that step again from 0. The steps
              cannot be moved, only added and taken out. Esc stops.
            </p>
          </div>

          <div className={section()}>
            <p className={label()}>Pointer</p>

            <p className={text()}>
              The Pointer tab works like the Keyboard tab, for the places that
              do not take keys: a step clicks a position instead of pressing a
              key. Press + Add for each step, press its Position to pick it on
              the screen or type its X and Y, give it what it does when it
              begins (none, Retry or Practice) and how many times it clicks.
              Times reads like 0 / 100: the clicks made so far, in silver and
              counting up by itself, and the number you set (0 keeps the step
              until you press Done). It all goes one click at a time, and
              nothing is counted while another click waits. Every wait is one of
              1.3, 1.6 or 1.9 seconds, picked at random each time: a step waits
              and clicks its action, waits and clicks its position, waits and
              presses the right arrow, and so on again and again. When it has
              made its clicks and pressed the arrow of the last, it waits and
              clicks Done, and the next step begins; after the last it is the
              first again. Its Actions, shortcuts and positions are its own, not
              the Keyboard tab&apos;s, and its steps cannot be moved, only added
              and taken out. Count says how many times it has clicked. The
              number of the step under way is in orange, and the arrow beside
              Step starts over from the first step with every count at 0. Only
              one tab runs at a time, and Esc stops it.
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
