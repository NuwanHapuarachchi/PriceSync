import { formatDistanceToNow } from "date-fns";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Progress } from "@/components/ui/progress";
import { mockJobs, jobStatusColor, tierColor } from "@/lib/mocks";

export function Jobs() {
  const jobs = mockJobs;
  const success = jobs.filter((j) => j.status === "success").length;
  const successRate = (success / jobs.length) * 100;

  return (
    <div>
      <PageHeader
        title="Crawl Jobs"
        description="Worker queue, recent runs, and tier dispatch decisions."
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-4">
          <Card><CardContent className="p-5"><div className="text-xs uppercase tracking-wider text-muted-foreground">Queue depth</div><div className="mt-2 font-mono text-2xl font-semibold">128</div><div className="mt-1 text-xs text-muted-foreground">across 3 priorities</div></CardContent></Card>
          <Card><CardContent className="p-5"><div className="text-xs uppercase tracking-wider text-muted-foreground">Active workers</div><div className="mt-2 font-mono text-2xl font-semibold">12 / 16</div><Progress value={75} className="mt-2 h-1.5" /></CardContent></Card>
          <Card><CardContent className="p-5"><div className="text-xs uppercase tracking-wider text-muted-foreground">Success rate</div><div className="mt-2 font-mono text-2xl font-semibold">{successRate.toFixed(1)}%</div><Progress value={successRate} className="mt-2 h-1.5" /></CardContent></Card>
          <Card><CardContent className="p-5"><div className="text-xs uppercase tracking-wider text-muted-foreground">Avg duration</div><div className="mt-2 font-mono text-2xl font-semibold">1.8s</div><div className="mt-1 text-xs text-muted-foreground">p95 5.4s</div></CardContent></Card>
        </div>
        <Card className="overflow-hidden p-0">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/40 hover:bg-muted/40">
                <TableHead>Job ID</TableHead>
                <TableHead>SKU</TableHead>
                <TableHead>Domain</TableHead>
                <TableHead>Tier</TableHead>
                <TableHead>Proxy</TableHead>
                <TableHead className="text-right">Risk</TableHead>
                <TableHead className="text-right">Duration</TableHead>
                <TableHead className="text-right">Retries</TableHead>
                <TableHead>Started</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.map((j) => (
                <TableRow key={j.id}>
                  <TableCell className="font-mono text-xs">{j.id}</TableCell>
                  <TableCell className="font-mono text-xs">{j.skuCode}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{j.domain}</TableCell>
                  <TableCell><Badge variant="outline" className={`font-mono text-[10px] ${tierColor(j.tier)}`}>{j.tier}</Badge></TableCell>
                  <TableCell className="text-xs">{j.proxy}</TableCell>
                  <TableCell className="text-right font-mono text-xs">{j.riskScore.toFixed(2)}</TableCell>
                  <TableCell className="text-right font-mono text-xs">{j.durationMs}ms</TableCell>
                  <TableCell className="text-right font-mono text-xs">{j.retries}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{formatDistanceToNow(new Date(j.startedAt), { addSuffix: true })}</TableCell>
                  <TableCell><Badge variant="outline" className={`text-[10px] capitalize ${jobStatusColor(j.status)}`}>{j.status}</Badge></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      </div>
    </div>
  );
}
