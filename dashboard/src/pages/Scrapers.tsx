import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useRiskScores } from "@/hooks/use-api";

const tiers = [
  ["T1", "curl_cffi", "TLS fingerprinted HTTP client for lightweight pages"],
  ["T2", "Playwright", "Browser tier for JavaScript-heavy product pages"],
  ["T3", "Camoufox", "Hardened browser tier for difficult anti-bot flows"],
] as const;

export function Scrapers() {
  const { data: riskScores, isLoading, error } = useRiskScores();

  return (
    <div>
      <PageHeader
        title="Scraper Tiers"
        description="Configured scraper tiers and live domain risk observations."
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 lg:grid-cols-3">
          {tiers.map(([tier, name, description]) => (
            <Card key={tier}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{tier} — {name}</CardTitle>
                  <Badge variant="outline" className="font-mono text-[10px]">configured</Badge>
                </div>
                <CardDescription>{description}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Domain risk observations</CardTitle>
            <CardDescription>Derived from `request_logs` over the last 7 days.</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
              </div>
            ) : error ? (
              <div className="p-6 text-sm text-destructive">Failed to load domain risk: {error.message}</div>
            ) : !riskScores?.length ? (
              <div className="p-6 text-sm text-muted-foreground">No request log samples yet.</div>
            ) : (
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
                  {riskScores.map((row) => {
                    const tier = row.block_rate > 0.2 ? "T3" : row.block_rate > 0.08 ? "T2" : "T1";
                    return (
                      <tr key={row.domain}>
                        <td className="px-4 py-3 font-mono text-xs">{row.domain}</td>
                        <td className="px-4 py-3 text-right font-mono">{(row.block_rate * 100).toFixed(1)}%</td>
                        <td className="px-4 py-3 text-right font-mono">{row.sample_size.toLocaleString()}</td>
                        <td className="px-4 py-3"><Badge variant="outline" className="font-mono text-[10px]">{tier}</Badge></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
