import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowLeft, Camera, ExternalLink, Pencil, RefreshCw } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { useScreenshotUrl, useSkusRaw, usePriceHistory, useTriggerCrawl } from "@/hooks/use-api";
import { statusColor } from "@/lib/display";
import { SkuEditDialog } from "@/components/sku-edit-dialog";
import type { PriceEventRead, SkuDisplay, SkuStatus } from "@/lib/types";

function EvidenceCard({ event }: { event: PriceEventRead }) {
  const { data, isLoading, isError } = useScreenshotUrl(event.id);
  const screenshotUrl = data?.url;
  const isRemoteImage = screenshotUrl?.startsWith("http");

  return (
    <div className="overflow-hidden rounded-md border border-border bg-muted/30">
      <div className="aspect-[4/3] bg-muted/40">
        {isLoading ? (
          <Skeleton className="h-full w-full rounded-none" />
        ) : isRemoteImage && screenshotUrl ? (
          <img src={screenshotUrl} alt={`${event.domain} evidence`} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full items-center justify-center px-4 text-center text-xs text-muted-foreground">
            {isError ? "No screenshot stored for this event" : screenshotUrl ?? "Screenshot unavailable"}
          </div>
        )}
      </div>
      <div className="flex items-center justify-between gap-3 border-t border-border p-3">
        <div className="min-w-0">
          <div className="truncate font-mono text-xs">{event.domain}</div>
          <div className="text-[10px] text-muted-foreground">{new Date(event.scraped_at).toLocaleString()}</div>
        </div>
        {screenshotUrl && (
          <a href={screenshotUrl} target="_blank" rel="noreferrer">
            <Button variant="ghost" size="icon" aria-label="Open evidence">
              <ExternalLink className="h-3.5 w-3.5" />
            </Button>
          </a>
        )}
      </div>
    </div>
  );
}

export function SkuDetail() {
  const { skuId } = useParams<{ skuId: string }>();
  const { data: skus, isLoading: skusLoading } = useSkusRaw();
  const { data: priceHistory, isLoading: historyLoading } = usePriceHistory(skuId);
  const triggerCrawl = useTriggerCrawl();
  const [activeTab, setActiveTab] = useState("history");
  const [editOpen, setEditOpen] = useState(false);

  const sku = skus?.find((s) => s.sku_id === skuId);

  if (skusLoading) {
    return (
      <div className="p-6 space-y-4">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-4 sm:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />)}
        </div>
      </div>
    );
  }

  if (!sku) {
    return (
      <div className="p-12 text-center">
        <p className="text-muted-foreground">SKU not found.</p>
        <Link to="/skus" className="mt-4 inline-block text-sm text-primary hover:underline">← Back to SKUs</Link>
      </div>
    );
  }

  const prices = sku.competitors.map((c) => c.price).filter((p): p is number => p != null);
  const minComp = prices.length ? Math.min(...prices) : null;
  const maxComp = prices.length ? Math.max(...prices) : null;

  // Derive status
  const latestScrape = sku.competitors
    .map((c) => c.scraped_at)
    .filter((s): s is string => s != null)
    .sort()
    .pop();
  const isStale = latestScrape ? Date.now() - new Date(latestScrape).getTime() > 24 * 60 * 60 * 1000 : true;
  const status: SkuStatus = sku.competitors.length === 0 ? "paused" : isStale ? "stale" : "healthy";

  // Shape the raw SKU into the SkuDisplay the shared edit dialog expects.
  const editSku: SkuDisplay = {
    id: sku.sku_id,
    code: sku.internal_sku,
    title: sku.product_name ?? sku.internal_sku,
    minComp,
    maxComp,
    avgComp: null,
    ourPrice: sku.our_price,
    delta: null,
    lastCheck: latestScrape ?? null,
    status,
    competitors: sku.competitors.length,
    competitorData: sku.competitors,
    targetGeos: sku.target_geos,
  };

  // Price history chart data
  const chartData = (priceHistory ?? []).map((e) => ({
    t: e.scraped_at.slice(0, 10),
    price: e.price != null ? Number(e.price) : null,
    domain: e.domain,
  })).reverse();

  return (
    <div>
      <SkuEditDialog sku={editOpen ? editSku : null} onClose={() => setEditOpen(false)} />
      <PageHeader
        title={sku.internal_sku}
        description={sku.product_name ?? sku.internal_sku}
        actions={
          <>
            <Link to="/skus"><Button variant="ghost" size="sm"><ArrowLeft className="mr-1.5 h-3.5 w-3.5" /> All SKUs</Button></Link>
            <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil className="mr-1.5 h-3.5 w-3.5" /> Edit
            </Button>
            <Button variant="outline" size="sm" onClick={() => setActiveTab("evidence")}>
              <Camera className="mr-1.5 h-3.5 w-3.5" /> Evidence
            </Button>
            <Button
              size="sm"
              onClick={() => triggerCrawl.mutate({ sku_ids: [skuId!] })}
              disabled={triggerCrawl.isPending}
            >
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              {triggerCrawl.isPending ? "Crawling…" : "Crawl now"}
            </Button>
          </>
        }
      />
      <div className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-4">
          <Card><CardContent className="p-4"><div className="text-xs uppercase tracking-wider text-muted-foreground">Competitors</div><div className="mt-1 font-mono text-xl font-semibold">{sku.competitors.length}</div></CardContent></Card>
          <Card><CardContent className="p-4"><div className="text-xs uppercase tracking-wider text-muted-foreground">Min comp</div><div className="mt-1 font-mono text-xl font-semibold">{minComp != null ? `$${minComp.toFixed(2)}` : "—"}</div></CardContent></Card>
          <Card><CardContent className="p-4"><div className="text-xs uppercase tracking-wider text-muted-foreground">Max comp</div><div className="mt-1 font-mono text-xl font-semibold">{maxComp != null ? `$${maxComp.toFixed(2)}` : "—"}</div></CardContent></Card>
          <Card><CardContent className="p-4"><div className="text-xs uppercase tracking-wider text-muted-foreground">Status</div><div className="mt-1"><Badge variant="outline" className={`capitalize ${statusColor(status as "healthy" | "stale" | "paused" | "undercut")}`}>{status}</Badge></div></CardContent></Card>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList>
            <TabsTrigger value="history">Price history</TabsTrigger>
            <TabsTrigger value="competitors">Competitors ({sku.competitors.length})</TabsTrigger>
            <TabsTrigger value="evidence">Evidence</TabsTrigger>
          </TabsList>

          <TabsContent value="history">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle>Price trend</CardTitle>
                <CardDescription>Scraped competitor prices over time</CardDescription>
              </CardHeader>
              <CardContent className="h-80">
                {historyLoading ? (
                  <Skeleton className="h-full w-full" />
                ) : chartData.length === 0 ? (
                  <div className="flex items-center justify-center h-full text-sm text-muted-foreground">
                    No price history yet. Trigger a crawl to start collecting data.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData} margin={{ top: 5, right: 8, left: -10, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" />
                      <XAxis dataKey="t" tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "var(--color-muted-foreground)" }} tickLine={false} axisLine={false} domain={["auto", "auto"]} />
                      <Tooltip contentStyle={{ background: "var(--color-popover)", border: "1px solid var(--color-border)", borderRadius: 8, fontSize: 12 }} />
                      <Line type="monotone" dataKey="price" name="Price" stroke="var(--color-chart-1)" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="competitors">
            <Card>
              <CardContent className="p-0">
                <table className="w-full text-sm">
                  <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium">Domain</th>
                      <th className="px-4 py-3 text-right font-medium">Price</th>
                      <th className="px-4 py-3 text-left font-medium">Stock</th>
                      <th className="px-4 py-3 text-left font-medium">Shipping</th>
                      <th className="px-4 py-3 text-left font-medium w-48">Confidence</th>
                      <th className="px-4 py-3 text-left font-medium">Tier</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {sku.competitors.map((c, i) => (
                      <tr key={i}>
                        <td className="px-4 py-3 font-mono text-xs">{c.domain}</td>
                        <td className="px-4 py-3 text-right font-mono">{c.price != null ? `$${Number(c.price).toFixed(2)}` : "—"}</td>
                        <td className="px-4 py-3"><Badge variant="outline" className="text-[10px]">{c.stock_status ?? "Unknown"}</Badge></td>
                        <td className="px-4 py-3 text-xs">{c.shipping_cost != null ? `$${Number(c.shipping_cost).toFixed(2)}` : "—"}</td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            <Progress value={c.confidence != null ? Number(c.confidence) * 100 : 0} className="h-1.5" />
                            <span className="font-mono text-xs text-muted-foreground">{c.confidence != null ? `${(Number(c.confidence) * 100).toFixed(0)}%` : "—"}</span>
                          </div>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs">{c.tier_used != null ? `T${c.tier_used}` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="evidence">
            <Card>
              <CardContent className="p-6">
                {historyLoading ? (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="aspect-[4/3]" />)}
                  </div>
                ) : (priceHistory ?? []).length === 0 ? (
                  <div className="py-10 text-center text-sm text-muted-foreground">
                    No crawl evidence yet. Trigger a crawl to capture screenshots.
                  </div>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {(priceHistory ?? []).slice(0, 12).map((event) => (
                      <EvidenceCard key={event.id} event={event} />
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
