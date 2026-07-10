import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Pencil, Plus, Search } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { Sparkline } from "@/components/sparkline";
import { useCreateSku, useSkus } from "@/hooks/use-api";
import type { SkuDisplay } from "@/lib/types";
import { SkuEditDialog } from "@/components/sku-edit-dialog";
import { statusColor } from "@/lib/display";

export function Skus() {
  const { data: skus, isLoading, error } = useSkus();
  const createSku = useCreateSku();
  const [q, setQ] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [internalSku, setInternalSku] = useState("");
  const [productName, setProductName] = useState("");
  const [ourPrice, setOurPrice] = useState("");
  const [targetGeos, setTargetGeos] = useState("US");
  const [competitorUrls, setCompetitorUrls] = useState("");

  // Edit dialog state
  const [editing, setEditing] = useState<SkuDisplay | null>(null);

  const filtered = (skus ?? []).filter((s) =>
    !q || s.code.toLowerCase().includes(q.toLowerCase()) || s.title.toLowerCase().includes(q.toLowerCase()),
  );

  function resetForm() {
    setInternalSku("");
    setProductName("");
    setOurPrice("");
    setTargetGeos("US");
    setCompetitorUrls("");
  }

  function parseCompetitorUrls() {
    return competitorUrls
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [rawUrl, rawGeo] = line.split(",").map((part) => part.trim());
        const url = new URL(rawUrl);
        const domain = url.hostname.replace(/^www\./, "");
        return { domain, url: rawUrl, geo: rawGeo || "US" };
      });
  }

  function submitSku(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!internalSku.trim()) {
      toast.error("SKU code is required");
      return;
    }
    if (ourPrice.trim() && Number.isNaN(Number(ourPrice))) {
      toast.error("Our price must be a number");
      return;
    }

    let parsedUrls: { domain: string; url: string; geo?: string }[] = [];
    try {
      parsedUrls = parseCompetitorUrls();
    } catch {
      toast.error("Competitor URLs must be valid http or https URLs");
      return;
    }

    createSku.mutate(
      {
        internal_sku: internalSku.trim(),
        product_name: productName.trim() || undefined,
        our_price: ourPrice.trim() ? Number(ourPrice) : undefined,
        target_geos: targetGeos
          .split(",")
          .map((geo) => geo.trim().toUpperCase())
          .filter(Boolean),
        competitor_urls: parsedUrls,
      },
      {
        onSuccess: () => {
          toast.success("SKU added");
          setDialogOpen(false);
          resetForm();
        },
        onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to add SKU"),
      },
    );
  }

  function openEdit(sku: SkuDisplay) {
    setEditing(sku);
  }

  return (
    <div>
      <PageHeader
        title="SKU Manager"
        description={isLoading ? "Loading…" : `${skus?.length ?? 0} tracked SKUs across competitor sources.`}
        actions={
          <Button size="sm" onClick={() => setDialogOpen(true)}>
            <Plus className="mr-1.5 h-3.5 w-3.5" /> Add SKU
          </Button>
        }
      />
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add SKU</DialogTitle>
            <DialogDescription>
              Track a product and optional competitor URLs.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={submitSku} className="space-y-4">
            <div className="grid gap-2">
              <Label htmlFor="internal-sku">SKU code</Label>
              <Input
                id="internal-sku"
                value={internalSku}
                onChange={(event) => setInternalSku(event.target.value)}
                placeholder="NVDA-RTX-4090"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="product-name">Product name</Label>
              <Input
                id="product-name"
                value={productName}
                onChange={(event) => setProductName(event.target.value)}
                placeholder="NVIDIA GeForce RTX 4090"
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="grid gap-2">
                <Label htmlFor="our-price">Our price</Label>
                <Input
                  id="our-price"
                  type="number"
                  min="0"
                  step="0.01"
                  value={ourPrice}
                  onChange={(event) => setOurPrice(event.target.value)}
                  placeholder="1599.99"
                />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="target-geos">Target geos</Label>
                <Input
                  id="target-geos"
                  value={targetGeos}
                  onChange={(event) => setTargetGeos(event.target.value)}
                  placeholder="US, GB"
                />
              </div>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="competitor-urls">Competitor URLs</Label>
              <Textarea
                id="competitor-urls"
                value={competitorUrls}
                onChange={(event) => setCompetitorUrls(event.target.value)}
                placeholder={"https://www.newegg.com/product/123, US\nhttps://www.amazon.com/dp/example, US"}
                className="min-h-24 font-mono text-xs"
              />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createSku.isPending}>
                {createSku.isPending ? "Adding..." : "Add SKU"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <SkuEditDialog sku={editing} onClose={() => setEditing(null)} />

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
                  <TableHead className="w-[200px] text-center">SKU</TableHead>
                  <TableHead className="text-center">Title</TableHead>
                  <TableHead className="text-center">Min comp</TableHead>
                  <TableHead className="text-center">Max comp</TableHead>
                  <TableHead className="text-center">Competitors</TableHead>
                  <TableHead className="text-center">Trend</TableHead>
                  <TableHead className="text-center">Status</TableHead>
                  <TableHead className="w-[96px] text-center">Edit</TableHead>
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
                    <TableCell className="text-center">
                      <Button
                        variant="outline"
                        size="sm"
                        className="h-8 gap-1.5"
                        aria-label={`Edit ${s.code}`}
                        onClick={() => openEdit(s)}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        Edit
                      </Button>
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
