import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useOrganizationContext } from "@/hooks/use-organization-context";

/** The usage range, shared by every page of the organization. */
export default function OrganizationDaysSelect() {
  const { days, onDaysChange } = useOrganizationContext();

  return (
    <Select
      onValueChange={(value) => onDaysChange(Number(value))}
      value={String(days)}
    >
      <SelectTrigger
        aria-label="Time range"
        className="h-9! min-w-32 bg-white text-xs"
      >
        <SelectValue />
      </SelectTrigger>

      <SelectContent>
        <SelectItem value="1">Last 24 hours</SelectItem>

        <SelectItem value="7">Last 7 days</SelectItem>

        <SelectItem value="30">Last 30 days</SelectItem>

        <SelectItem value="60">Last 60 days</SelectItem>

        <SelectItem value="90">Last 90 days</SelectItem>
      </SelectContent>
    </Select>
  );
}
