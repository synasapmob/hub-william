import { useEffect, useRef, useState } from "react";
import { AudioLines, Play } from "lucide-react";

import type { SessionStep } from "@/services/skills/skills-preview";
import useNearScreen from "@/hooks/use-near-screen";

import SkillsCatalogSession from "./skills-catalog-session";
import SkillsCatalogVideo from "./skills-catalog-video";

const progressCircumference = 2 * Math.PI * 25;

interface ClipProps {
  src: string;
  playing: boolean;
}

function Clip({ src, playing }: ClipProps) {
  const clip = useRef<HTMLVideoElement>(null);
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    if (playing) {
      clip.current?.play().catch(() => {});
    } else {
      clip.current?.pause();
      if (clip.current) clip.current.currentTime = 0;
    }
  }, [playing]);

  return (
    <>
      <SkillsCatalogVideo
        ref={clip}
        src={src}
        muted
        loop
        playsInline
        preload="metadata"
        onPlay={() => setProgress(0)}
        onTimeUpdate={(event) => {
          const { currentTime, duration } = event.currentTarget;
          setProgress(
            Number.isFinite(duration) && duration > 0
              ? (currentTime / duration) * 100
              : 0,
          );
        }}
        className="size-full object-cover transition-transform duration-500 group-hover:scale-105"
      />

      <div
        className="pointer-events-none absolute inset-0 z-10"
        aria-hidden="true"
      >
        <div className="absolute right-3 bottom-3">
          <div className="relative grid size-10 place-items-center rounded-full bg-black/70 text-white shadow-lg backdrop-blur-sm">
            <svg
              viewBox="0 0 60 60"
              className="absolute inset-0 size-full -rotate-90"
            >
              <circle
                cx="30"
                cy="30"
                r="25"
                fill="none"
                stroke="currentColor"
                strokeOpacity="0.45"
                strokeWidth="3"
              />
              <circle
                cx="30"
                cy="30"
                r="25"
                fill="none"
                stroke="currentColor"
                strokeWidth="3"
                strokeLinecap="round"
                strokeDasharray={progressCircumference}
                strokeDashoffset={
                  progressCircumference * (1 - (playing ? progress : 0) / 100)
                }
              />
            </svg>

            {playing ? (
              <AudioLines className="size-4 animate-pulse" />
            ) : (
              <Play className="size-4 fill-current" />
            )}
          </div>
        </div>
      </div>
    </>
  );
}

interface SkillsCatalogMediaProps {
  video?: string;
  session?: readonly SessionStep[];
  hovered: boolean;
}

/**
 * The picture on the card of a skill or of a shot, one ratio for all of them so
 * the cards line up: its video, or else its example session. Videos play only
 * while hovered and on screen. Sessions run only while on screen.
 */
export default function SkillsCatalogMedia({
  video,
  session,
  hovered,
}: SkillsCatalogMediaProps) {
  const { ref, near: visible, seen } = useNearScreen<HTMLDivElement>("0px");

  return (
    <div
      ref={ref}
      className="relative aspect-21/9 w-full overflow-hidden bg-zinc-950"
    >
      {video && seen ? <Clip src={video} playing={visible && hovered} /> : null}

      {!video && session && visible ? (
        <SkillsCatalogSession variant="card" steps={session} />
      ) : null}
    </div>
  );
}
