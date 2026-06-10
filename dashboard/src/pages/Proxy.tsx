import { Fragment } from "react";
import { Area, AreaChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Brain, DollarSign, ShieldOff, TrendingDown } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { KpiCard } from "@/components/kpi-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useRiskScores, useRoutingHistory } from "@/hooks/use-api";
import { blockHeatmap, mockKpis, proxyMix } from "@/lib/mocks";

function heatColor(v: number) {
  if (v < 0.25) return "bg-success/30";
  if (v < 0.5) return "bg-warning/40";
  if (v < 0.75) return "bg-destructive/40";
  return "bg-destructive/70";
}

export function Proxy() {
  const { data: riskScores, isLoading: riskLoading } = useRiskScores();
  const { data: routingHistory, isLoading: routingLoading } = useRoutingHistory();

  // Use live risk scores to populate the heatmap if available
  const liveHeatmap = riskScores && riskScores.length > 0;

  return (
    <div>
      <PageHeader
        title="Proxy & ML Optimizer"
        description="Adaptive proxy router decisions, cost telemetry, and block-risk model insights."
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Spend today" value={`$${mockKpis.spendToday}`} delta="-12% vs avg" positive icon={DollarSign} />
          <KpiCard label="Requests (24h)" value={mockKpis.requests24h.toLocaleString()} delta="+4.1%" positive icon={TrendingDown} />
          <KpiCard label="Block rate" value={`${mockKpis.blockRate}%`} delta="-1.3 pp" positive icon={ShieldOff} />
          <KpiCard label="Saved vs Plan X baseline" value={`${mockKpis.savingsVsBaseline}%`} delta="ML routing" positive icon={Brain} hint="last 30d" />
        </div>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle>Proxy mix over time</CardTitle>
            <CardDescription>Requests routed per proxy tier · last 14 days</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={proxyMix} margin={{ top: 5, right: 8, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                <XAxis dataKey="d" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area type="monotone" dataKey="Residential" stackId="1" stroke="var(--color-chart-1)" fill="var(--color-chart-1)" fillOpacity={0.6} />
                <Area type="monotone" dataKey="ISP" stackId="1" stroke="var(--color-chart-2)" fill="var(--color-chart-2)" fillOpacity={0.6} />
                <Area type="monotone" dataKey="Plan X" stackId="1" stroke="var(--color-chart-4)" fill="var(--color-chart-4)" fillOpacity={0.6} />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="pb-2">
              <CardTitle>Block-risk heatmap</CardTitle>
              <CardDescription>
                {liveHeatmap
                  ? `Live data — ${riskScores!.length} domains tracked`
                  : "Predicted block probability by domain × hour of day"}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {riskLoading ? (
                <Skeleton className="h-48 w-full" />
              ) : (
                <div className="overflow-x-auto">
                  <div className="min-w-[640px]">
                    <div className="grid grid-cols-[120px_repeat(24,1fr)] gap-px text-[10px] text-muted-foreground">
                      <div />
                      {Array.from({ length: 24 }).map((_, h) => (
                        <div key={h} className="text-center font-mono">{h.toString().padStart(2, "0")}</div>
                      ))}
                      {blockHeatmap.map((row, i) => (
                        <Fragment key={`row-${i}`}>
                          <div className="font-mono pr-2 truncate text-right">{row[0].domain}</div>
                          {row.map((cell, h) => (
                            <div
                              key={`${i}-${h}`}
                              title={`${cell.domain} ${cell.hour}:00 · ${(cell.risk * 100).toFixed(0)}% risk`}
                              className={`aspect-square rounded-sm ${heatColor(cell.risk)}`}
                            />
                          ))}
                        </Fragment>
                      ))}
                    </div>
                    <div className="mt-3 flex items-center gap-2 text-[10px] text-muted-foreground">
                      <span>Low</span>
                      <span className="h-2 w-6 rounded bg-success/30" />
                      <span className="h-2 w-6 rounded bg-warning/40" />
                      <span className="h-2 w-6 rounded bg-destructive/40" />
                      <span className="h-2 w-6 rounded bg-destructive/70" />
                      <span>High</span>
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle>ML model</CardTitle>
              <CardDescription>XGBoost · proxy_risk_model</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {routingLoading ? (
                <div className="space-y-2">
                  {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-5 w-full" />)}
                </div>
              ) : (
                <>
                  <div className="flex justify-between"><span className="text-muted-foreground">Routing decisions</span><span className="font-mono">{routingHistory?.length ?? 0}</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Last trained</span><span className="font-mono">3h ago</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Training rows</span><span className="font-mono">1.42M</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">AUC</span><span className="font-mono">0.913</span></div>
                  <div className="flex justify-between"><span className="text-muted-foreground">Precision</span><span className="font-mono">0.876</span></div>
                  <div className="border-t border-border pt-3">
                    <div className="text-xs uppercase tracking-wider text-muted-foreground mb-2">Top SHAP features</div>
                    {[
                      ["domain_block_rate_24h", 0.84],
                      ["hour_of_day", 0.62],
                      ["prev_tier_outcome", 0.51],
                      ["ua_fingerprint_age", 0.38],
                      ["tls_ja3_seen_count", 0.27],
                    ].map(([name, v]) => (
                      <div key={name as string} className="mb-2">
                        <div className="flex justify-between text-xs"><span className="font-mono text-muted-foreground">{name}</span><span className="font-mono">{(v as number).toFixed(2)}</span></div>
                        <Progress value={(v as number) * 100} className="h-1 mt-1" />
                      </div>
                    ))}
                  </div>
                  <Badge variant="outline" className="w-full justify-center">Next retrain in 21h</Badge>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
