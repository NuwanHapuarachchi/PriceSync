import { useState } from "react";
import { Link } from "react-router-dom";
import { formatDistanceToNow } from "date-fns";
import { CheckCircle2, Clock, ExternalLink } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAlerts, useDismissAlert } from "@/hooks/use-api";
import { severityColor } from "@/lib/display";
import { cn } from "@/lib/utils";
import type { AlertDisplay } from "@/lib/types";

export function Alerts() {
  const { data: alerts, isLoading, error } = useAlerts();
  const dismissMutation = useDismissAlert();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "open" | "dismissed">("open");

  const allAlerts = alerts ?? [];
  const list = allAlerts.filter((a: AlertDisplay) =>
    filter === "all" || (filter === "open" ? !a.dismissed : a.dismissed),
  );
  const selected = list.find((a: AlertDisplay) => a.id === selectedId) ?? list[0] ?? null;

  const openCount = allAlerts.filter((a: AlertDisplay) => !a.dismissed).length;
  const dismissedCount = allAlerts.filter((a: AlertDisplay) => a.dismissed).length;

  return (
    <div>
      <PageHeader
        title="Alerts"
        description={isLoading ? "Loading…" : `${openCount} open · ${dismissedCount} dismissed`}
        actions={
          <div className="flex rounded-md border border-border p-0.5 text-xs">
            {(["open", "all", "dismissed"] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={cn(
                  "rounded px-2.5 py-1 capitalize transition-colors",
                  filter === f ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground",
                )}
              >
                {f}
              </button>
            ))}
          </div>
        }
      />

      {error ? (
        <div className="p-8 text-center">
          <p className="text-destructive text-sm">Failed to load alerts: {error.message}</p>
        </div>
      ) : isLoading ? (
        <div className="p-6 space-y-3">
          {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-20 w-full" />)}
        </div>
      ) : (
        <div className="grid gap-0 p-6 lg:grid-cols-[420px_1fr]">
          <Card className="overflow-hidden p-0 lg:rounded-r-none">
            <div className="max-h-[calc(100vh-220px)] overflow-y-auto divide-y divide-border [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
              {list.length === 0 ? (
                <div className="p-8 text-center text-sm text-muted-foreground">No alerts in this category.</div>
              ) : (
                list.map((a: AlertDisplay) => (
                  <button
                    key={a.id}
                    onClick={() => setSelectedId(a.id)}
                    className={cn(
                      "w-full text-left p-4 transition-colors hover:bg-muted/40",
                      selected?.id === a.id && "bg-muted/60",
                    )}
                  >
                    <div className="flex items-start gap-2">
                      <Badge variant="outline" className={`text-[10px] capitalize shrink-0 ${severityColor(a.severity)}`}>{a.severity}</Badge>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-medium truncate">{a.title}</div>
                        <div className="mt-0.5 text-xs text-muted-foreground line-clamp-2">{a.message}</div>
                        <div className="mt-1.5 flex items-center gap-1 text-[10px] text-muted-foreground">
                          <Clock className="h-2.5 w-2.5" />
                          {formatDistanceToNow(new Date(a.createdAt), { addSuffix: true })}
                        </div>
                      </div>
                    </div>
                  </button>
                ))
              )}
            </div>
          </Card>
          <Card className="p-0 lg:rounded-l-none lg:border-l-0">
            {selected ? (
              <CardContent className="p-6">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <Badge variant="outline" className={`capitalize ${severityColor(selected.severity)}`}>{selected.severity} · {selected.type.replace("_", " ")}</Badge>
                    <h2 className="mt-3 text-lg font-semibold">{selected.title}</h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      SKU <Link to={`/skus/${selected.skuId}`} className="font-mono text-primary hover:underline">{selected.skuId.slice(0, 8)}</Link>
                      {" "}· {formatDistanceToNow(new Date(selected.createdAt), { addSuffix: true })}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {!selected.dismissed && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => dismissMutation.mutate(selected.id)}
                        disabled={dismissMutation.isPending}
                      >
                        <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" />
                        {dismissMutation.isPending ? "Dismissing…" : "Dismiss"}
                      </Button>
                    )}
                    <Link to={`/skus/${selected.skuId}`}><Button size="sm">Open SKU <ExternalLink className="ml-1.5 h-3.5 w-3.5" /></Button></Link>
                  </div>
                </div>
                <div className="mt-6 rounded-lg border border-border bg-muted/30 p-4 text-sm">{selected.message}</div>
                <div className="mt-6">
                  <h3 className="text-sm font-semibold">Suggested action</h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {selected.type === "undercut" && "Match the competitor price within 1%, or hold and monitor sell-through for 24h."}
                    {selected.type === "stockout" && "Increase price by 2–4% while the top competitor is out of stock."}
                    {selected.type === "scrape_failure" && "Promote target to Tier 2 (Playwright). ML router will adapt automatically after 24h."}
                    {selected.type === "price_spike" && "Review pricing rules — competitor inventory or demand may have shifted."}
                  </p>
                </div>
              </CardContent>
            ) : (
              <CardContent className="p-6 text-sm text-muted-foreground text-center">Select an alert to view details.</CardContent>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
