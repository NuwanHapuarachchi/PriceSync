import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useRiskScores } from "@/hooks/use-api";
import { tierStats } from "@/lib/mocks";

export function Scrapers() {
  const { data: riskScores, isLoading } = useRiskScores();

  return (
    <div>
      <PageHeader
        title="Scraper Tiers"
        description="Health of curl_cffi, Playwright, and Camoufox tiers."
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 lg:grid-cols-3">
          {tierStats.map((t, i) => (
            <Card key={t.tier}>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{t.tier}</CardTitle>
                  <Badge variant="outline" className={`text-[10px] font-mono ${t.success > 90 ? "bg-success/15 text-success border-success/30" : t.success > 85 ? "bg-warning/20 text-warning-foreground border-warning/40" : "bg-destructive/15 text-destructive border-destructive/30"}`}>
                    {t.success}% ok
                  </Badge>
                </div>
                <CardDescription>{["TLS fingerprint bypass", "JS-heavy SPAs + DataDome", "Cloudflare / Akamai hardened"][i]}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div>
                  <div className="flex justify-between text-xs mb-1"><span className="text-muted-foreground">Success rate</span><span className="font-mono">{t.success}%</span></div>
                  <Progress value={t.success} className="h-1.5" />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div><div className="text-xs text-muted-foreground">p50 latency</div><div className="mt-1 font-mono text-lg">{t.p50}ms</div></div>
                  <div><div className="text-xs text-muted-foreground">p95 latency</div><div className="mt-1 font-mono text-lg">{t.p95}ms</div></div>
                  <div><div className="text-xs text-muted-foreground">Concurrency</div><div className="mt-1 font-mono text-lg">{t.concurrency}</div></div>
                  <div><div className="text-xs text-muted-foreground">Failures 24h</div><div className="mt-1 font-mono text-lg">{t.failures24h}</div></div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Tier dispatch by domain</CardTitle>
            <CardDescription>
              {isLoading
                ? "Loading…"
                : riskScores && riskScores.length > 0
                  ? `Live risk data — ${riskScores.length} domains`
                  : "ML router preferred tier per target over the last 24h"
              }
            </CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {isLoading ? (
              <div className="p-4 space-y-2">
                {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
              </div>
            ) : riskScores && riskScores.length > 0 ? (
              <table className="w-full text-sm">
                <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium">Domain</th>
                    <th className="px-4 py-3 text-right font-medium">Block rate</th>
                    <th className="px-4 py-3 text-right font-medium">Sample size</th>
                    <th className="px-4 py-3 text-left font-medium">Suggested tier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {riskScores.map((r) => {
                    const tier = r.block_rate > 0.2 ? "T3" : r.block_rate > 0.08 ? "T2" : "T1";
                    return (
                      <tr key={r.domain}>
                        <td className="px-4 py-3 font-mono text-xs">{r.domain}</td>
                        <td className="px-4 py-3 text-right font-mono">{(r.block_rate * 100).toFixed(1)}%</td>
                        <td className="px-4 py-3 text-right font-mono">{r.sample_size.toLocaleString()}</td>
                        <td className="px-4 py-3"><Badge variant="outline" className="font-mono text-[10px]">{tier}</Badge></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : (
              <table className="w-full text-sm">
                <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium">Domain</th>
                    <th className="px-4 py-3 text-left font-medium">Preferred tier</th>
                    <th className="px-4 py-3 text-right font-medium">Requests</th>
                    <th className="px-4 py-3 text-right font-medium">Success</th>
                    <th className="px-4 py-3 text-right font-medium">Avg latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {[
                    ["amazon.com", "T2", 14_823, 92.4, 1820],
                    ["newegg.com", "T1", 9_412, 96.1, 410],
                    ["bestbuy.com", "T2", 7_280, 88.7, 2110],
                    ["mouser.com", "T1", 5_104, 97.8, 320],
                    ["walmart.com", "T3", 4_220, 79.3, 4180],
                    ["bhphotovideo.com", "T1", 3_661, 94.5, 540],
                  ].map(([d, tier, req, suc, lat]) => (
                    <tr key={d as string}>
                      <td className="px-4 py-3 font-mono text-xs">{d}</td>
                      <td className="px-4 py-3"><Badge variant="outline" className="font-mono text-[10px]">{tier as string}</Badge></td>
                      <td className="px-4 py-3 text-right font-mono">{(req as number).toLocaleString()}</td>
                      <td className="px-4 py-3 text-right font-mono">{suc}%</td>
                      <td className="px-4 py-3 text-right font-mono">{lat as number}ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
