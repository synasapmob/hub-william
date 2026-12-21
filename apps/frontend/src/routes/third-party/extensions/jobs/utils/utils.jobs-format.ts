const POSTED = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
  year: "numeric",
});

const AGO = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

const UNITS: readonly [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86_400],
  ["hour", 3_600],
  ["minute", 60],
];

/** The day a job was posted, such as `29 Nov 2026`, from the `YYYY-MM-DD` the API gives; a dash when it has none. */
export function postedLabel(postedOn: string | null) {
  if (!postedOn) return "—";

  const day = new Date(`${postedOn}T00:00:00Z`);

  return Number.isNaN(day.getTime()) ? "—" : POSTED.format(day);
}

/** How long ago something happened, such as `12 minutes ago` or `yesterday`; `just now` inside the first minute. */
export function agoLabel(iso: string | null, now = new Date()) {
  if (!iso) return "not yet";

  const seconds = Math.round((now.getTime() - new Date(iso).getTime()) / 1000);

  if (Number.isNaN(seconds)) return "not yet";

  for (const [unit, size] of UNITS) {
    if (seconds >= size) return AGO.format(-Math.floor(seconds / size), unit);
  }

  return "just now";
}
