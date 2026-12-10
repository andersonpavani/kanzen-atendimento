import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

/** Indicador de carregamento. */
export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("animate-spin text-muted-foreground", className)} />;
}
