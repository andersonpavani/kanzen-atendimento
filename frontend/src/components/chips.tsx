/** Chips padronizados de etiqueta e situação dos atendimentos. */
import { cn } from "cn";

import { labelInfo, STATUS_CHIP, STATUS_NAMES } from "@/lib/labels";
import type { TicketLabel, TicketStatus } from "@/types";

export function LabelChip({
  label,
  className,
  showName = true,
}: {
  label: TicketLabel;
  className?: string;
  showName?: boolean;
}) {
  const info = labelInfo(label);
  const Icon = info.icon;
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        info.chip,
        className,
      )}
      title={info.name}
    >
      <Icon className="size-3" />
      {showName ? info.name : <span className="sr-only">{info.name}</span>}
    </span>
  );
}

export function StatusChip({ status, className }: { status: TicketStatus; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        STATUS_CHIP[status],
        className,
      )}
    >
      {STATUS_NAMES[status]}
    </span>
  );
}
