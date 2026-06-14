import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";

export function KpiCard({
  label,
  value,
  delta,
  positive,
  icon: Icon,
  hint,
}: {
  label: string;
  value: string;
  delta?: string;
  positive?: boolean | null;
  icon: LucideIcon;
  hint?: string;
}) {
  const DeltaIcon = positive === null ? Minus : positive ? ArrowUpRight : ArrowDownRight;
  return (
    <Card className="relative overflow-hidden">
      <CardContent className="p-5">
        <div className="flex items-start justify-between">
          <div>
            <div className="text-xs font-medium uppercase tracking-wider text-muted-foreground">{label}</div>
            <div className="mt-2 font-mono text-2xl font-semibold tracking-tight">{value}</div>
          </div>
          <div className="rounded-md bg-primary/10 p-2 text-primary">
            <Icon className="h-4 w-4" />
          </div>
        </div>
        <div className="mt-3 flex items-center gap-2 text-xs">
          {delta && (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 font-mono",
                positive === null
                  ? "bg-muted text-muted-foreground"
                  : positive
                    ? "bg-success/15 text-success"
                    : "bg-destructive/15 text-destructive",
              )}
            >
              <DeltaIcon className="h-3 w-3" />
              {delta}
            </span>
          )}
          {hint && <span className="text-muted-foreground">{hint}</span>}
        </div>
      </CardContent>
    </Card>
  );
}
