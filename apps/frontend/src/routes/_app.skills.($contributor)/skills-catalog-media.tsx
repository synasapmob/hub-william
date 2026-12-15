import { useEffect, useRef } from "react";

import type { SessionStep } from "@/services/skills/skills-preview";
import useNearScreen from "@/hooks/use-near-screen";

import SkillsCatalogSession from "./skills-catalog-session";
import SkillsCatalogVideo from "./skills-catalog-video";

interface ClipProps {
  src: string;
  /** Whether the card is on the screen: it plays then, and is paused when it is not. */
  visible: boolean;
}

function Clip({ src, visible }: ClipProps) {
  const clip = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (visible) {
      clip.current?.play().catch(() => {});
    } else {
      clip.current?.pause();
    }
  }, [visible]);

  return (
    <SkillsCatalogVideo
      ref={clip}
      src={src}
      autoPlay
      muted
      loop
      playsInline
      preload="metadata"
      className="size-full object-cover transition-transform duration-500 group-hover:scale-105"
    />
  );
}

interface SkillsCatalogMediaProps {
  video?: string;
  session?: readonly SessionStep[];
}

/**
 * The picture on the card of a skill or of a shot, one ratio for all of them so
 * the cards line up: its video, or else its example session, which play on their
 * own, muted so that the browser lets them, and again and again, but only while
 * the card is on the screen. A video is asked for when the card first appears and
 * is paused when it leaves; a session, which is a timer, is only there while the
 * card is on the screen. With a thousand cards that is the difference between a
 * page and a stall.
 */
export default function SkillsCatalogMedia({
  video,
  session,
}: SkillsCatalogMediaProps) {
  const { ref, near: visible, seen } = useNearScreen<HTMLDivElement>("0px");

  return (
    <div
      ref={ref}
      className="relative aspect-21/9 w-full overflow-hidden bg-zinc-950"
    >
      {video && seen ? <Clip src={video} visible={visible} /> : null}

      {!video && session && visible ? (
        <SkillsCatalogSession variant="card" steps={session} />
      ) : null}
    </div>
  );
}
