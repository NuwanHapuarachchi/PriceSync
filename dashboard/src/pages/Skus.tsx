import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, Upload } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { Sparkline } from "@/components/sparkline";
import { useSkus } from "@/hooks/use-api";
import { statusColor } from "@/lib/mocks";
import { cn } from "@/lib/utils";

export function Skus() {
  const { data: skus, isLoading, error } = useSkus();
  const [q, setQ] = useState("");

  const filtered = (skus ?? []).filter((s) =>
    !q || s.code.toLowerCase().includes(q.toLowerCase()) || s.title.toLowerCase().includes(q.toLowerCase()),
  );

  return (
    <div>
      <PageHeader
        title="SKU Manager"
        description={isLoading ? "Loading…" : `${skus?.length ?? 0} tracked SKUs across competitor sources.`}
        actions={
          <>
            <Button variant="outline" size="sm"><Upload className="mr-1.5 h-3.5 w-3.5" /> Import CSV</Button>
            <Button size="sm"><Plus className="mr-1.5 h-3.5 w-3.5" /> Add SKU</Button>
          </>
        }
      />
      <div className="space-y-4 p-6">
        <div className="flex items-center gap-2">
          <div className="relative flex-1 max-w-sm">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input className="pl-8" placeholder="Search SKU code or title…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <Button variant="outline" size="sm">Status: All</Button>
        </div>

        {error ? (
          <Card className="p-8 text-center">
            <p className="text-destructive text-sm">Failed to load SKUs: {error.message}</p>
            <p className="text-muted-foreground text-xs mt-2">Is the backend running at localhost:8000?</p>
          </Card>
        ) : isLoading ? (
          <Card className="p-4">
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          </Card>
        ) : filtered.length === 0 ? (
          <Card className="p-8 text-center">
            <p className="text-muted-foreground text-sm">{q ? "No SKUs match your search." : "No SKUs tracked yet. Add one to get started."}</p>
          </Card>
        ) : (
          <Card className="overflow-hidden p-0">
            <Table>
              <TableHeader>
                <TableRow className="bg-muted/40 hover:bg-muted/40">
                  <TableHead className="w-[200px]">SKU</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead className="text-right">Min comp</TableHead>
                  <TableHead className="text-right">Max comp</TableHead>
                  <TableHead className="text-right">Competitors</TableHead>
                  <TableHead>Trend</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((s) => (
                  <TableRow key={s.id} className="cursor-pointer">
                    <TableCell className="font-mono text-xs">
                      <Link to={`/skus/${s.id}`} className="hover:underline">{s.code}</Link>
                    </TableCell>
                    <TableCell className="max-w-[280px] truncate text-sm">{s.title}</TableCell>
                    <TableCell className="text-right font-mono text-sm text-muted-foreground">
                      {s.minComp != null ? `$${s.minComp.toFixed(2)}` : "—"}
                    </TableCell>
                    <TableCell className="text-right font-mono text-sm text-muted-foreground">
                      {s.maxComp != null ? `$${s.maxComp.toFixed(2)}` : "—"}
                    </TableCell>
                    <TableCell className="text-right font-mono text-sm">{s.competitors}</TableCell>
                    <TableCell>
                      {s.competitorData.length > 1 ? (
                        <Sparkline
                          data={s.competitorData.map((c) => c.price ?? 0).slice(0, 7)}
                          color="var(--color-primary)"
                        />
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline" className={`capitalize text-[10px] ${statusColor(s.status)}`}>{s.status}</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Card>
        )}
      </div>
    </div>
  );
}
