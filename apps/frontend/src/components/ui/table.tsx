import * as React from "react";
import { tv } from "tailwind-variants";

const tableContainer = tv({ base: "relative w-full overflow-x-auto" });

const table = tv({ base: "w-full caption-bottom text-sm" });

// containerProps reaches the scroll container rather than the table, which a
// caller capping the height needs: the container is the scrolling box, so a
// max-height on the table itself would be ignored, a sticky header would have
// nothing to stick to, and the tabIndex that makes a scrolling region reachable
// by keyboard belongs on the box that scrolls.
function Table({
  className,
  containerProps,
  ...props
}: React.ComponentProps<"table"> & {
  containerProps?: React.ComponentProps<"div">;
}) {
  return (
    <div
      data-slot="table-container"
      {...containerProps}
      className={tableContainer({ className: containerProps?.className })}
    >
      <table data-slot="table" className={table({ className })} {...props} />
    </div>
  );
}

const tableHeader = tv({ base: "[&_tr]:border-b" });

function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return (
    <thead
      data-slot="table-header"
      className={tableHeader({ className })}
      {...props}
    />
  );
}

const tableBody = tv({ base: "[&_tr:last-child]:border-0" });

function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody
      data-slot="table-body"
      className={tableBody({ className })}
      {...props}
    />
  );
}

const tableFooter = tv({
  base: "border-t bg-muted/50 font-medium [&>tr]:last:border-b-0",
});

function TableFooter({ className, ...props }: React.ComponentProps<"tfoot">) {
  return (
    <tfoot
      data-slot="table-footer"
      className={tableFooter({ className })}
      {...props}
    />
  );
}

const tableRow = tv({
  base: "border-b transition-colors hover:bg-muted/50 has-aria-expanded:bg-muted/50 data-[state=selected]:bg-muted",
});

function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr data-slot="table-row" className={tableRow({ className })} {...props} />
  );
}

const tableHead = tv({
  base: "h-10 px-2 text-left align-middle font-medium whitespace-nowrap text-foreground has-[[role=checkbox]]:pr-0",
});

function TableHead({ className, ...props }: React.ComponentProps<"th">) {
  return (
    <th
      data-slot="table-head"
      className={tableHead({ className })}
      {...props}
    />
  );
}

const tableCell = tv({
  base: "p-2 align-middle whitespace-nowrap has-[[role=checkbox]]:pr-0",
});

function TableCell({ className, ...props }: React.ComponentProps<"td">) {
  return (
    <td
      data-slot="table-cell"
      className={tableCell({ className })}
      {...props}
    />
  );
}

const tableCaption = tv({ base: "mt-4 text-sm text-muted-foreground" });

function TableCaption({
  className,
  ...props
}: React.ComponentProps<"caption">) {
  return (
    <caption
      data-slot="table-caption"
      className={tableCaption({ className })}
      {...props}
    />
  );
}

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
};
