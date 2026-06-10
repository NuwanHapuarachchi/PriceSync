import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, AlertTriangle, Package, TrendingDown, Zap } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { KpiCard } from "@/components/kpi-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useSkus, useAlerts, useTriggerCrawl } from "@/hooks/use-api";
import { mockJobs, overviewSeries, jobStatusColor, tierColor, severityColor, mockKpis } from "@/lib/mocks";
import type { AlertDisplay } from "@/lib/types";

export function Overview() {
  const { data: skus, isLoading: skusLoading } = useSkus();
  const { data: alerts, isLoading: alertsLoading } = useAlerts();
  const triggerCrawl = useTriggerCrawl();

  const skuCount = skus?.length ?? 0;
  const activeAlerts = alerts?.filter((a: AlertDisplay) => !a.dismissed) ?? [];
  const criticalCount = activeAlerts.filter((a: AlertDisplay) => a.severity === "critical").length;

  const recentJobs = mockJobs.slice(0, 8);

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Live pricing intelligence and scraper infrastructure health."
        actions={
          <>
            <Button variant="outline" size="sm">Export</Button>
            <Button
              size="sm"
              onClick={() => triggerCrawl.mutate({ all_active: true })}
              disabled={triggerCrawl.isPending}
            >
              <Zap className="mr-1.5 h-3.5 w-3.5" />
              {triggerCrawl.isPending ? "Running…" : "Run crawl"}
            </Button>
          </>
        }
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {skusLoading ? (
            Array.from({ length: 4 }).map((_, i) => (
              <Card key={i}><CardContent className="p-5"><Skeleton className="h-16 w-full" /></CardContent></Card>
            ))
          ) : (
            <>
              <KpiCard label="Tracked SKUs" value={skuCount.toLocaleString()} delta={`${skuCount} total`} positive icon={Package} />
              <KpiCard label="Active alerts" value={String(activeAlerts.length)} delta={`${criticalCount} critical`} positive={false} icon={AlertTriangle} />
              <KpiCard label="Scrape success (24h)" value="—" delta="Connect backend" positive={null} icon={Activity} hint="needs request_logs" />
              <KpiCard label="Avg price Δ vs comp" value="—" delta="Needs myPrice" positive={null} icon={TrendingDown} hint="add reference_price" />
            </>
          )}
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="flex-row items-center justify-between space-y-0 pb-2">
              <div>
                <CardTitle>Proxy spend vs blocks</CardTitle>
                <CardDescription>$ spent and blocked requests · last 14 days</CardDescription>
              </div>
              <Badge variant="outline" className="font-mono">14d</Badge>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={overviewSeries} margin={{ top: 5, right: 8, left: -10, bottom: 0 }}>
                  <defs>
                    <linearGradient id="spend" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--color-chart-1)" stopOpacity={0.45} />
                      <stop offset="100%" stopColor="var(--color-chart-1)" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="blocks" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--color-destructive)" stopOpacity={0.45} />
                      <stop offset="100%" stopColor="var(--color-destructive)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                  <XAxis dataKey="d" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                  <YAxis yAxisId="l" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                  <YAxis yAxisId="r" orientation="right" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 8, fontSize: 12 }} />
                  <Area yAxisId="l" type="monotone" dataKey="spend" name="Spend ($)" stroke="var(--color-chart-1)" fill="url(#spend)" strokeWidth={2} />
                  <Area yAxisId="r" type="monotone" dataKey="blocks" name="Blocks" stroke="var(--color-destructive)" fill="url(#blocks)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Alert feed</CardTitle>
                <CardDescription>Most recent · unresolved</CardDescription>
              </div>
              <Link to="/alerts"><Button variant="ghost" size="sm">All →</Button></Link>
            </CardHeader>
            <CardContent>
              {alertsLoading ? (
                <div className="space-y-3">
                  {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}
                </div>
              ) : activeAlerts.length === 0 ? (
                <p className="text-sm text-muted-foreground py-8 text-center">No active alerts</p>
              ) : (
                <div className="space-y-3">
                  {activeAlerts.slice(0, 5).map((a: AlertDisplay) => (
                    <div key={a.id} className="rounded-lg border border-border p-3">
                      <div className="flex items-start gap-2">
                        <Badge variant="outline" className={`text-[10px] capitalize ${severityColor(a.severity)}`}>{a.severity}</Badge>
                        <div className="min-w-0 flex-1">
                          <div className="text-sm font-medium truncate">{a.title}</div>
                          <div className="mt-0.5 text-xs text-muted-foreground line-clamp-2">{a.message}</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Recent crawl activity</CardTitle>
                <CardDescription>Last 8 jobs across all workers</CardDescription>
              </div>
              <Link to="/jobs">
                <Button variant="ghost" size="sm">View all →</Button>
              </Link>
            </CardHeader>
            <CardContent>
              <div className="divide-y divide-border">
                {recentJobs.map((j) => (
                  <div key={j.id} className="flex items-center gap-3 py-2.5 text-sm">
                    <Badge variant="outline" className={`font-mono text-[10px] ${tierColor(j.tier)}`}>{j.tier}</Badge>
                    <span className="font-mono text-xs text-muted-foreground w-20 truncate">{j.id}</span>
                    <span className="font-medium flex-1 truncate">{j.skuCode}</span>
                    <span className="text-xs text-muted-foreground hidden sm:inline w-32 truncate">{j.domain}</span>
                    <span className="font-mono text-xs text-muted-foreground w-16 text-right">{j.durationMs}ms</span>
                    <Badge variant="outline" className={`text-[10px] capitalize ${jobStatusColor(j.status)}`}>{j.status}</Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0 pb-2">
              <div>
                <CardTitle>Daily request volume</CardTitle>
                <CardDescription>Total scrape requests · 14 days</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={overviewSeries} margin={{ top: 5, right: 8, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                  <XAxis dataKey="d" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 8, fontSize: 12 }} />
                  <Bar dataKey="requests" fill="var(--color-primary)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
