import { Link } from "react-router-dom";
import { Activity, AlertTriangle, Package, TrendingDown, Zap } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { KpiCard } from "@/components/kpi-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { DeleteSkuButton } from "@/components/delete-sku-button";
import { useSkus, useAlerts, useRiskScores, useTriggerCrawl } from "@/hooks/use-api";
import { severityColor, statusColor } from "@/lib/display";
import type { AlertDisplay, SkuDisplay } from "@/lib/types";

export function Overview() {
  const { data: skus, isLoading: skusLoading, error: skusError } = useSkus();
  const { data: alerts, isLoading: alertsLoading, error: alertsError } = useAlerts();
  const { data: riskScores, isLoading: riskLoading } = useRiskScores();
  const triggerCrawl = useTriggerCrawl();

  const skuCount = skus?.length ?? 0;
  const activeAlerts = alerts?.filter((a: AlertDisplay) => !a.dismissed) ?? [];
  const criticalCount = activeAlerts.filter((a: AlertDisplay) => a.severity === "critical").length;
  const pricedSkus = (skus ?? []).filter((sku: SkuDisplay) => sku.minComp != null && sku.ourPrice != null);
  const avgDelta = pricedSkus.length
    ? pricedSkus.reduce((sum, sku) => sum + (sku.delta ?? 0), 0) / pricedSkus.length
    : null;
  const avgBlockRate = riskScores?.length
    ? riskScores.reduce((sum, row) => sum + row.block_rate, 0) / riskScores.length
    : null;

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Live pricing intelligence and scraper infrastructure health."
        actions={
          <Button
            size="sm"
            onClick={() => triggerCrawl.mutate({ all_active: true })}
            disabled={triggerCrawl.isPending}
          >
            <Zap className="mr-1.5 h-3.5 w-3.5" />
            {triggerCrawl.isPending ? "Running..." : "Run crawl"}
          </Button>
        }
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {skusLoading || alertsLoading || riskLoading ? (
            Array.from({ length: 4 }).map((_, i) => (
              <Card key={i}><CardContent className="p-5"><Skeleton className="h-16 w-full" /></CardContent></Card>
            ))
          ) : (
            <>
              <KpiCard label="Tracked SKUs" value={skuCount.toLocaleString()} delta={`${skuCount} total`} positive={null} icon={Package} />
              <KpiCard label="Active alerts" value={String(activeAlerts.length)} delta={`${criticalCount} critical`} positive={criticalCount === 0} icon={AlertTriangle} />
              <KpiCard
                label="Avg block rate"
                value={avgBlockRate != null ? `${(avgBlockRate * 100).toFixed(1)}%` : "—"}
                positive={avgBlockRate != null ? avgBlockRate < 0.1 : null}
                icon={Activity}
                hint={riskScores?.length ? `${riskScores.length} domains` : "needs request logs"}
              />
              <KpiCard
                label="Avg comp delta"
                value={avgDelta != null ? `$${avgDelta.toFixed(2)}` : "—"}
                positive={avgDelta != null ? avgDelta >= 0 : null}
                icon={TrendingDown}
                hint={pricedSkus.length ? `${pricedSkus.length} priced SKUs` : "needs our price"}
              />
            </>
          )}
        </div>

        {(skusError || alertsError) && (
          <Card className="border-destructive/40">
            <CardContent className="p-4 text-sm text-destructive">
              {skusError ? `SKU query failed: ${skusError.message}` : null}
              {alertsError ? ` Alert query failed: ${alertsError.message}` : null}
            </CardContent>
          </Card>
        )}

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Tracked SKUs</CardTitle>
                <CardDescription>Current competitor coverage and freshness.</CardDescription>
              </div>
              <Link to="/skus"><Button variant="ghost" size="sm">All SKUs</Button></Link>
            </CardHeader>
            <CardContent>
              {skusLoading ? (
                <div className="space-y-3">
                  {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
                </div>
              ) : !skus?.length ? (
                <p className="py-8 text-center text-sm text-muted-foreground">No SKUs tracked yet.</p>
              ) : (
                <div className="divide-y divide-border">
                  {skus.slice(0, 12).map((sku: SkuDisplay) => (
                    <div key={sku.id} className="flex items-center gap-3 py-2.5 text-sm">
                      <Badge variant="outline" className={`text-[10px] capitalize ${statusColor(sku.status)}`}>{sku.status}</Badge>
                      <Link to={`/skus/${sku.id}`} className="min-w-0 flex-1 truncate font-medium hover:underline">
                        {sku.title}
                      </Link>
                      <span className="hidden font-mono text-xs text-muted-foreground sm:inline">{sku.code}</span>
                      <span className="font-mono text-xs text-muted-foreground">
                        {sku.minComp != null ? `$${sku.minComp.toFixed(2)}` : "pending"}
                      </span>
                      <DeleteSkuButton skuId={sku.id} skuTitle={sku.title} />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Alert feed</CardTitle>
                <CardDescription>Most recent unresolved alerts.</CardDescription>
              </div>
              <Link to="/alerts"><Button variant="ghost" size="sm">All</Button></Link>
            </CardHeader>
            <CardContent>
              {alertsLoading ? (
                <div className="space-y-3">
                  {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}
                </div>
              ) : activeAlerts.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">No active alerts</p>
              ) : (
                <div className="space-y-3">
                  {activeAlerts.slice(0, 5).map((alert: AlertDisplay) => (
                    <div key={alert.id} className="rounded-md border border-border p-3">
                      <div className="flex items-start gap-2">
                        <Badge variant="outline" className={`text-[10px] capitalize ${severityColor(alert.severity)}`}>{alert.severity}</Badge>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-sm font-medium">{alert.title}</div>
                          <div className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">{alert.message}</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
