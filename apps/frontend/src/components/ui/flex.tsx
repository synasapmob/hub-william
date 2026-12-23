import type { HTMLAttributes, ReactNode } from "react";
import { tv } from "tailwind-variants";

interface FlexProps extends HTMLAttributes<HTMLDivElement> {
  children?: ReactNode;
}

const flex = tv({ base: "flex" });

export default function Flex({ className, ...props }: FlexProps) {
  return <div className={flex({ className })} {...props} />;
}
