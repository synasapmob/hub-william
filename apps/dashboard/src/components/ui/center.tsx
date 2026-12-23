import type { HTMLAttributes, ReactNode } from "react";
import { tv } from "tailwind-variants";

interface CenterProps extends HTMLAttributes<HTMLDivElement> {
  children?: ReactNode;
}

const center = tv({ base: "flex items-center justify-center" });

export default function Center({ className, ...props }: CenterProps) {
  return <div className={center({ className })} {...props} />;
}
