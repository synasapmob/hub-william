import * as React from "react";
import { Switch as SwitchPrimitive } from "radix-ui";
import { tv } from "tailwind-variants";

const switchRoot = tv({
  base: "peer inline-flex h-5 w-9 shrink-0 items-center rounded-full border border-transparent bg-input transition-colors outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50 data-checked:bg-primary",
});

function Switch({
  className,
  ...props
}: React.ComponentProps<typeof SwitchPrimitive.Root>) {
  return (
    <SwitchPrimitive.Root
      data-slot="switch"
      className={switchRoot({ className })}
      {...props}
    >
      <SwitchPrimitive.Thumb
        data-slot="switch-thumb"
        className="pointer-events-none block size-4 translate-x-0.5 rounded-full bg-background shadow-xs ring-0 transition-transform data-checked:translate-x-4.5"
      />
    </SwitchPrimitive.Root>
  );
}

export { Switch };
