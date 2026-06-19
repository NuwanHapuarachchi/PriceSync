import { formatDistanceToNow } from "date-fns";
import { Brain, GitBranch, ShieldOff, Target } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { KpiCard } from "@/components/kpi-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useRiskScores, useRoutingHistory } from "@/hooks/use-api";

export function Proxy() {
  const { data: riskScores, isLoading: riskLoading, error: riskError } = useRiskScores();
  const { data: routingHistory, isLoading: routingLoading, error: routingError } = useRoutingHistory();

  const domainsTracked = riskScores?.length ?? 0;
  const sampleSize = riskScores?.reduce((sum, row) => sum + Number(row.sample_size), 0) ?? 0;
  const avgBlockRate = riskScores?.length
    ? riskScores.reduce((sum, row) => sum + Number(row.block_rate), 0) / riskScores.length
    : null;
  const lastDecision = routingHistory?.[0];

  return (
    <div>
      <PageHeader
        title="Proxy & ML Optimizer"
        description="Live risk scores and routing decisions from request logs."
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Domains tracked" value={String(domainsTracked)} positive={null} icon={Target} />
          <KpiCard label="Samples (7d)" value={sampleSize.toLocaleString()} positive={null} icon={GitBranch} />
          <KpiCard
            label="Avg block rate"
            value={avgBlockRate != null ? `${(avgBlockRate * 100).toFixed(1)}%` : "—"}
            positive={avgBlockRate != null ? avgBlockRate < 0.1 : null}
            icon={ShieldOff}
          />
          <KpiCard label="Routing decisions" value={String(routingHistory?.length ?? 0)} positive={null} icon={Brain} />
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Risk scores</CardTitle>
              <CardDescription>Calculated from recent request log outcomes.</CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {riskLoading ? (
                <div className="space-y-2 p-4">
                  {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
                </div>
              ) : riskError ? (
                <div className="p-6 text-sm text-destructive">Failed to load risk scores: {riskError.message}</div>
              ) : !riskScores?.length ? (
                <div className="p-6 text-sm text-muted-foreground">No request log samples yet.</div>
              ) : (
                <table className="w-full text-sm">
                  <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium">Domain</th>
                      <th className="px-4 py-3 text-right font-medium">Block rate</th>
                      <th className="px-4 py-3 text-right font-medium">Samples</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {riskScores.map((row) => (
                      <tr key={row.domain}>
                        <td className="px-4 py-3 font-mono text-xs">{row.domain}</td>
                        <td className="px-4 py-3 text-right font-mono">{(Number(row.block_rate) * 100).toFixed(1)}%</td>
                        <td className="px-4 py-3 text-right font-mono">{Number(row.sample_size).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Routing history</CardTitle>
              <CardDescription>
                {lastDecision
                  ? `Latest decision ${formatDistanceToNow(new Date(lastDecision.created_at), { addSuffix: true })}`
                  : "Recent proxy router decisions."}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {routingLoading ? (
                <div className="space-y-2 p-4">
                  {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
                </div>
              ) : routingError ? (
                <div className="p-6 text-sm text-destructive">Failed to load routing history: {routingError.message}</div>
              ) : !routingHistory?.length ? (
                <div className="p-6 text-sm text-muted-foreground">No routing decisions logged yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                      <tr>
                        <th className="px-3 py-3 text-left font-medium">Domain</th>
                        <th className="px-3 py-3 text-left font-medium">Country</th>
                        <th className="px-3 py-3 text-left font-medium">Exit IP</th>
                        <th className="px-3 py-3 text-left font-medium">Tier</th>
                        <th className="px-3 py-3 text-left font-medium">Status</th>
                        <th className="px-3 py-3 text-left font-medium">Reason</th>
                        <th className="px-3 py-3 text-left font-medium">Action</th>
                        <th className="px-3 py-3 text-left font-medium">Proxy</th>
                        <th className="px-3 py-3 text-right font-medium">Risk</th>
                        <th className="px-3 py-3 text-right font-medium">When</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {routingHistory.map((row) => (
                        <tr key={row.id}>
                          <td className="px-3 py-3 font-mono text-xs">{row.domain ?? "—"}</td>
                          <td className="px-3 py-3 font-mono text-xs uppercase">{row.country ?? "—"}</td>
                          <td className="px-3 py-3 font-mono text-xs">{row.exit_ip ?? "—"}</td>
                          <td className="px-3 py-3 font-mono text-xs">
                            {row.tier_used != null ? `T${row.tier_used}` : "—"}
                          </td>
                          <td className="px-3 py-3">
                            {row.success == null ? (
                              <span className="text-muted-foreground">—</span>
                            ) : row.success ? (
                              <span className="font-medium text-emerald-600 dark:text-emerald-400">✓ ok</span>
                            ) : (
                              <span className="font-medium text-destructive">✗ fail</span>
                            )}
                          </td>
                          <td className="px-3 py-3">
                            {row.failure_owner ? (
                              <div className="flex max-w-56 flex-col gap-1">
                                <Badge variant="outline" className="w-fit text-[10px]">
                                  {row.failure_owner.replaceAll("_", " ")}
                                </Badge>
                                <span className="text-xs text-muted-foreground">
                                  {row.failure_reason ?? row.error_type ?? "—"}
                                </span>
                              </div>
                            ) : (
                              <span className="text-muted-foreground">—</span>
                            )}
                          </td>
                          <td className="px-3 py-3">
                            <Badge variant="outline" className="text-[10px]">{row.action}</Badge>
                          </td>
                          <td className="px-3 py-3 font-mono text-xs">{row.proxy_type ?? "—"}</td>
                          <td className="px-3 py-3 text-right font-mono">
                            {row.block_risk != null ? row.block_risk.toFixed(3) : "—"}
                          </td>
                          <td className="px-3 py-3 text-right text-xs text-muted-foreground whitespace-nowrap">
                            {formatDistanceToNow(new Date(row.created_at), { addSuffix: true })}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
