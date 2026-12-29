/** A count as a badge shows it: exact up to 99, then "99+". */
export function badgeCount(count: number) {
  return count > 99 ? "99+" : String(count);
}
