import { useRef } from "react";

/**
 * Opens a dialog from a menu item, once the menu has closed.
 *
 * Focus is back on the menu's button by then, so that is where closing the
 * dialog returns it. Opened any sooner, the dialog would remember the item,
 * which is gone when it closes.
 */
export function useMenuDialog() {
  const openRef = useRef<(() => void) | null>(null);

  return {
    onMenuClosed: () => {
      openRef.current?.();
      openRef.current = null;
    },
    openAfterMenu: (open: () => void) => {
      openRef.current = open;
    },
  };
}
