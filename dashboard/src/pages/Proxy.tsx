import { formatDistanceToNow } from "date-fns";
import { Brain, GitBranch, ShieldOff, Target } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { KpiCard } from "@/components/kpi-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useRiskScores, useRoutingHistory } from "@/hooks/use-api";
import type { RiskScore, RoutingDecision } from "@/lib/types";

type CombinedRoutingRow = {
  domain: string;
  blockRate: number | null;
  sampleSize: number | null;
  decision: RoutingDecision | null;
};

function mergeRiskAndRouting(
  riskScores: RiskScore[] | undefined,
  routingHistory: RoutingDecision[] | undefined,
): CombinedRoutingRow[] {
  const rows = new Map<string, CombinedRoutingRow>();

  for (const risk of riskScores ?? []) {
    rows.set(risk.domain, {
      domain: risk.domain,
      blockRate: Number(risk.block_rate),
      sampleSize: Number(risk.sample_size),
      decision: null,
    });
  }

  for (const decision of routingHistory ?? []) {
    const domain = decision.domain ?? "unknown";
    const existing = rows.get(domain);
    if (!existing) {
      rows.set(domain, {
        domain,
        blockRate: null,
        sampleSize: null,
        decision,
      });
      continue;
    }
    if (!existing.decision) {
      existing.decision = decision;
    }
  }

  return Array.from(rows.values()).sort((a, b) => {
    const aTime = a.decision ? new Date(a.decision.created_at).getTime() : 0;
    const bTime = b.decision ? new Date(b.decision.created_at).getTime() : 0;
    if (aTime !== bTime) return bTime - aTime;
    return (b.blockRate ?? -1) - (a.blockRate ?? -1);
  });
}

export function Proxy() {
  const { data: riskScores, isLoading: riskLoading, error: riskError } = useRiskScores();
  const { data: routingHistory, isLoading: routingLoading, error: routingError } = useRoutingHistory();

  const domainsTracked = riskScores?.length ?? 0;
  const sampleSize = riskScores?.reduce((sum, row) => sum + Number(row.sample_size), 0) ?? 0;
  const avgBlockRate = riskScores?.length
    ? riskScores.reduce((sum, row) => sum + Number(row.block_rate), 0) / riskScores.length
    : null;
  const lastDecision = routingHistory?.[0];
  const combinedRows = mergeRiskAndRouting(riskScores, routingHistory);
  const isLoading = riskLoading || routingLoading;
  const loadError = riskError ?? routingError;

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
              <CardTitle>Domain risk & routing</CardTitle>
              <CardDescription>
                {lastDecision
                  ? `Latest decision ${formatDistanceToNow(new Date(lastDecision.created_at), { addSuffix: true })}`
                  : "Recent risk scores and latest proxy router decisions."}
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {isLoading ? (
                <div className="space-y-2 p-4">
                  {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
                </div>
              ) : loadError ? (
                <div className="p-6 text-sm text-destructive">Failed to load proxy data: {loadError.message}</div>
              ) : !combinedRows.length ? (
                <div className="p-6 text-sm text-muted-foreground">No request log samples or routing decisions yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                      <tr>
                        <th className="px-3 py-3 text-left font-medium">Domain</th>
                        <th className="px-3 py-3 text-right font-medium">Block rate</th>
                        <th className="px-3 py-3 text-right font-medium">Samples</th>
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
                      {combinedRows.map((row) => {
                        const decision = row.decision;
                        return (
                          <tr key={row.domain}>
                            <td className="px-3 py-3 font-mono text-xs">{row.domain}</td>
                            <td className="px-3 py-3 text-right font-mono">
                              {row.blockRate != null ? `${(row.blockRate * 100).toFixed(1)}%` : "—"}
                            </td>
                            <td className="px-3 py-3 text-right font-mono">
                              {row.sampleSize != null ? row.sampleSize.toLocaleString() : "—"}
                            </td>
                            <td className="px-3 py-3 font-mono text-xs uppercase">{decision?.country ?? "—"}</td>
                            <td className="px-3 py-3 font-mono text-xs">{decision?.exit_ip ?? "—"}</td>
                            <td className="px-3 py-3 font-mono text-xs">
                              {decision?.tier_used != null ? `T${decision.tier_used}` : "—"}
                            </td>
                            <td className="px-3 py-3">
                              {decision?.success == null ? (
                                <span className="text-muted-foreground">—</span>
                              ) : decision.success ? (
                                <span className="font-medium text-emerald-600 dark:text-emerald-400">✓ ok</span>
                              ) : (
                                <span className="font-medium text-destructive">✗ fail</span>
                              )}
                            </td>
                            <td className="px-3 py-3">
                              {decision?.failure_owner ? (
                                <div className="flex max-w-56 flex-col gap-1">
                                  <Badge variant="outline" className="w-fit text-[10px]">
                                    {decision.failure_owner.replaceAll("_", " ")}
                                  </Badge>
                                  <span className="text-xs text-muted-foreground">
                                    {decision.failure_reason ?? decision.error_type ?? "—"}
                                  </span>
                                </div>
                              ) : (
                                <span className="text-muted-foreground">—</span>
                              )}
                            </td>
                            <td className="px-3 py-3">
                              {decision ? (
                                <Badge variant="outline" className="text-[10px]">{decision.action}</Badge>
                              ) : (
                                <span className="text-muted-foreground">—</span>
                              )}
                            </td>
                            <td className="px-3 py-3 font-mono text-xs">{decision?.proxy_type ?? "—"}</td>
                            <td className="px-3 py-3 text-right font-mono">
                              {decision?.block_risk != null ? decision.block_risk.toFixed(3) : "—"}
                            </td>
                            <td className="px-3 py-3 text-right text-xs text-muted-foreground whitespace-nowrap">
                              {decision ? formatDistanceToNow(new Date(decision.created_at), { addSuffix: true }) : "—"}
                            </td>
                          </tr>
                        );
                      })}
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
