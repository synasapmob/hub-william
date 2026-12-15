import { useState, type ComponentProps } from "react";
import { tv } from "tailwind-variants";

import { Skeleton } from "@/components/ui/skeleton";
import Center from "@/components/ui/center";
import { Loader2Icon } from "lucide-react";

const video = tv({
  base: "size-full",
  variants: {
    loading: {
      true: "opacity-0",
    },
  },
});

/**
 * A video that keeps a skeleton in its place until its first frame is there, so
 * a clip that is still on its way does not read as a black screen that is broken.
 * The skeleton is also dropped when the clip fails, since waiting on it any
 * longer would not help. It is tied to the source, so a new clip waits again.
 * The skeleton fills the nearest positioned ancestor, so the box that holds the
 * video must be `relative`.
 */
export default function SkillsCatalogVideo({
  className,
  src,
  onError,
  onLoadedData,
  ...props
}: ComponentProps<"video">) {
  const [settledSource, setSettledSource] = useState<string | null>(null);
  const loading = settledSource !== (src ?? null);

  return (
    <>
      {loading ? (
        <Center className="absolute inset-0">
          <Loader2Icon className="text-white size-6 animate-spin absolute z-1" />

          <Skeleton
            role="status"
            aria-label="Loading video"
            className="size-full bg-zinc-400"
          />
        </Center>
      ) : null}

      <video
        {...props}
        src={src}
        className={video({ loading, className })}
        onLoadedData={(event) => {
          setSettledSource(src ?? null);
          onLoadedData?.(event);
        }}
        onError={(event) => {
          setSettledSource(src ?? null);
          onError?.(event);
        }}
      />
    </>
  );
}
