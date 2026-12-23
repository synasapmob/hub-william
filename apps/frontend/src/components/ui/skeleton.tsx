import * as React from "react";
import { tv } from "tailwind-variants";

const skeleton = tv({ base: "animate-pulse rounded-md bg-muted" });

function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div data-slot="skeleton" className={skeleton({ className })} {...props} />
  );
}

export { Skeleton };
