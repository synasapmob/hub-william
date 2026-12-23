import * as React from "react";
import { ChevronRight } from "lucide-react";
import { Slot } from "radix-ui";
import { tv } from "tailwind-variants";

function Breadcrumb({ ...props }: React.ComponentProps<"nav">) {
  return <nav aria-label="breadcrumb" data-slot="breadcrumb" {...props} />;
}

const breadcrumbList = tv({
  base: "flex flex-wrap items-center gap-1.5 text-sm wrap-break-word text-muted-foreground sm:gap-2.5",
});

function BreadcrumbList({ className, ...props }: React.ComponentProps<"ol">) {
  return (
    <ol
      data-slot="breadcrumb-list"
      className={breadcrumbList({ className })}
      {...props}
    />
  );
}

const breadcrumbItem = tv({ base: "inline-flex items-center gap-1.5" });

function BreadcrumbItem({ className, ...props }: React.ComponentProps<"li">) {
  return (
    <li
      data-slot="breadcrumb-item"
      className={breadcrumbItem({ className })}
      {...props}
    />
  );
}

const breadcrumbLink = tv({
  base: "rounded-sm transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden",
});

function BreadcrumbLink({
  asChild,
  className,
  ...props
}: React.ComponentProps<"a"> & {
  asChild?: boolean;
}) {
  const Comp = asChild ? Slot.Root : "a";

  return (
    <Comp
      data-slot="breadcrumb-link"
      className={breadcrumbLink({ className })}
      {...props}
    />
  );
}

const breadcrumbPage = tv({ base: "font-normal text-foreground" });

function BreadcrumbPage({ className, ...props }: React.ComponentProps<"span">) {
  return (
    <span
      data-slot="breadcrumb-page"
      role="link"
      aria-disabled="true"
      aria-current="page"
      className={breadcrumbPage({ className })}
      {...props}
    />
  );
}

const breadcrumbSeparator = tv({ base: "[&>svg]:size-3.5" });

function BreadcrumbSeparator({
  children,
  className,
  ...props
}: React.ComponentProps<"li">) {
  return (
    <li
      data-slot="breadcrumb-separator"
      role="presentation"
      aria-hidden="true"
      className={breadcrumbSeparator({ className })}
      {...props}
    >
      {children ?? <ChevronRight />}
    </li>
  );
}

export {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
};
