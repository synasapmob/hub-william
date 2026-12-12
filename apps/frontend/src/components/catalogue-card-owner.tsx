interface CatalogueCardOwnerProps {
  /** The GitHub login of whoever contributed it, or `default` for one Hub William ships, which `contributors/default` holds. */
  contributor: string;
}

/** Whose entry a card is: `@<login>`, or `@default` for one Hub William ships. The cards of the Tools, Extensions and Skills pages all end with it. */
export default function CatalogueCardOwner({
  contributor,
}: CatalogueCardOwnerProps) {
  return (
    <p className="mt-auto pt-3 font-mono text-[11px] text-slate-500">
      @{contributor}
    </p>
  );
}
