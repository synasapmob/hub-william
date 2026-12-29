import { Button } from "@/components/ui/button";

interface OrganizationErrorProps {
  error: Error;
  onRetry: () => void;
}

export default function OrganizationError({
  error,
  onRetry,
}: OrganizationErrorProps) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive"
    >
      <p>{error.message}</p>

      <Button className="mt-3" onClick={onRetry} size="sm" variant="outline">
        Retry
      </Button>
    </div>
  );
}
