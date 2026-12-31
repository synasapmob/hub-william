export default function AgentsPoolCardSkeleton() {
  return (
    <li
      aria-hidden="true"
      className="relative z-10 grid items-center gap-3 rounded-xl border border-zinc-200 bg-white p-4 shadow-xs sm:grid-cols-[minmax(0,1fr)_auto]"
    >
      <div className="space-y-2">
        <div className="h-3.5 w-36 max-w-full animate-pulse rounded bg-zinc-200" />

        <div className="h-3 w-24 animate-pulse rounded bg-zinc-100" />

        <div className="h-3 w-28 animate-pulse rounded bg-zinc-100" />
      </div>

      <div className="h-5 w-36 animate-pulse rounded-4xl bg-zinc-200" />
    </li>
  );
}
