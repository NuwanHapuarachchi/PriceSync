import { useEffect, useState, type FormEvent } from "react";
import { Plus, Trash2, Check } from "lucide-react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  useUpdateSku,
  useCompetitorUrls,
  useAddCompetitorUrl,
  useUpdateCompetitorUrl,
  useDeleteCompetitorUrl,
} from "@/hooks/use-api";
import type { SkuDisplay } from "@/lib/types";

function deriveDomain(rawUrl: string): string {
  return new URL(rawUrl).hostname.replace(/^www\./, "");
}

export function SkuEditDialog({ sku, onClose }: { sku: SkuDisplay | null; onClose: () => void }) {
  const updateSku = useUpdateSku();
  const { data: urls } = useCompetitorUrls(sku?.id);
  const addUrl = useAddCompetitorUrl();
  const updateUrl = useUpdateCompetitorUrl();
  const deleteUrl = useDeleteCompetitorUrl();

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [geos, setGeos] = useState("");

  // Local editable copies of each competitor URL row, keyed by id
  const [rowEdits, setRowEdits] = useState<Record<string, { url: string; geo: string }>>({});

  // New-URL inputs
  const [newUrl, setNewUrl] = useState("");
  const [newGeo, setNewGeo] = useState("US");

  // Prefill scalar fields when a SKU is selected
  useEffect(() => {
    if (!sku) return;
    setCode(sku.code);
    setName(sku.title === sku.code ? "" : sku.title);
    setPrice(sku.ourPrice != null ? String(sku.ourPrice) : "");
    setGeos((sku.targetGeos ?? []).join(", "));
    setNewUrl("");
    setNewGeo("US");
  }, [sku]);

  // Sync editable rows whenever the fetched URL list changes
  useEffect(() => {
    if (!urls) return;
    setRowEdits(
      Object.fromEntries(urls.map((u) => [u.id, { url: u.url, geo: u.geo ?? "US" }])),
    );
  }, [urls]);

  function saveScalars(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!sku) return;
    if (!code.trim()) {
      toast.error("Product ID is required");
      return;
    }
    if (price.trim() && Number.isNaN(Number(price))) {
      toast.error("Our price must be a number");
      return;
    }
    updateSku.mutate(
      {
        skuId: sku.id,
        payload: {
          internal_sku: code.trim(),
          product_name: name.trim() || undefined,
          our_price: price.trim() ? Number(price) : undefined,
          target_geos: geos
            .split(",")
            .map((g) => g.trim().toUpperCase())
            .filter(Boolean),
        },
      },
      {
        onSuccess: () => {
          toast.success("SKU updated");
          onClose();
        },
        onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to update SKU"),
      },
    );
  }

  function saveRow(id: string) {
    if (!sku) return;
    const edit = rowEdits[id];
    if (!edit) return;
    try {
      deriveDomain(edit.url); // validate parseable http(s) URL
    } catch {
      toast.error("Competitor URL must be a valid http or https URL");
      return;
    }
    updateUrl.mutate(
      { skuId: sku.id, urlId: id, payload: { url: edit.url.trim(), geo: edit.geo.trim() || "US" } },
      {
        onSuccess: () => toast.success("Competitor URL updated"),
        onError: (err) => toast.error(err instanceof Error ? err.message : "Update failed"),
      },
    );
  }

  function removeRow(id: string) {
    if (!sku) return;
    deleteUrl.mutate(
      { skuId: sku.id, urlId: id },
      {
        onSuccess: () => toast.success("Competitor URL removed"),
        onError: (err) => toast.error(err instanceof Error ? err.message : "Remove failed"),
      },
    );
  }

  function addRow() {
    if (!sku) return;
    if (!newUrl.trim()) {
      toast.error("Enter a competitor URL");
      return;
    }
    let domain: string;
    try {
      domain = deriveDomain(newUrl.trim());
    } catch {
      toast.error("Competitor URL must be a valid http or https URL");
      return;
    }
    addUrl.mutate(
      { skuId: sku.id, payload: { domain, url: newUrl.trim(), geo: newGeo.trim() || "US" } },
      {
        onSuccess: () => {
          toast.success("Competitor URL added");
          setNewUrl("");
          setNewGeo("US");
        },
        onError: (err) => toast.error(err instanceof Error ? err.message : "Add failed"),
      },
    );
  }

  return (
    <Dialog open={sku != null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Edit SKU</DialogTitle>
          <DialogDescription>{sku ? `Update every property of ${sku.code}.` : ""}</DialogDescription>
        </DialogHeader>

        <form onSubmit={saveScalars} className="space-y-4">
          <div className="grid gap-2">
            <Label htmlFor="edit-code">Product ID (SKU code)</Label>
            <Input id="edit-code" value={code} onChange={(e) => setCode(e.target.value)} placeholder="NVDA-RTX-4090" />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="edit-name">Product name</Label>
            <Input id="edit-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="NVIDIA GeForce RTX 4090" />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="grid gap-2">
              <Label htmlFor="edit-price">Our price</Label>
              <Input id="edit-price" type="number" min="0" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="1599.99" />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="edit-geos">Target geos</Label>
              <Input id="edit-geos" value={geos} onChange={(e) => setGeos(e.target.value)} placeholder="US, GB" />
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={updateSku.isPending}>
              {updateSku.isPending ? "Saving..." : "Save changes"}
            </Button>
          </DialogFooter>
        </form>

        <div className="mt-2 border-t pt-4">
          <Label className="text-sm font-medium">Competitor URLs</Label>
          <p className="mb-3 mt-1 text-xs text-muted-foreground">
            Edit a URL/geo and click ✓ to save; trash removes it from tracking. Changes here apply immediately.
          </p>

          <div className="space-y-2">
            {(urls ?? []).length === 0 && (
              <p className="text-xs text-muted-foreground">No competitor URLs yet — add one below.</p>
            )}
            {(urls ?? []).map((u) => {
              const edit = rowEdits[u.id] ?? { url: u.url, geo: u.geo ?? "US" };
              return (
                <div key={u.id} className="flex items-center gap-2">
                  <Input
                    value={edit.url}
                    onChange={(e) => setRowEdits((m) => ({ ...m, [u.id]: { ...edit, url: e.target.value } }))}
                    className="flex-1 font-mono text-xs"
                  />
                  <Input
                    value={edit.geo}
                    onChange={(e) => setRowEdits((m) => ({ ...m, [u.id]: { ...edit, geo: e.target.value } }))}
                    className="w-16 text-xs"
                    placeholder="US"
                  />
                  <Button type="button" variant="ghost" size="icon" className="h-8 w-8 shrink-0" aria-label="Save URL" disabled={updateUrl.isPending} onClick={() => saveRow(u.id)}>
                    <Check className="h-3.5 w-3.5" />
                  </Button>
                  <Button type="button" variant="ghost" size="icon" className="h-8 w-8 shrink-0 text-muted-foreground hover:text-destructive" aria-label="Remove URL" disabled={deleteUrl.isPending} onClick={() => removeRow(u.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              );
            })}
          </div>

          <div className="mt-3 flex items-center gap-2">
            <Input
              value={newUrl}
              onChange={(e) => setNewUrl(e.target.value)}
              placeholder="https://www.amazon.com/dp/…"
              className="flex-1 font-mono text-xs"
            />
            <Input value={newGeo} onChange={(e) => setNewGeo(e.target.value)} className="w-16 text-xs" placeholder="US" />
            <Button type="button" variant="outline" size="icon" className="h-8 w-8 shrink-0" aria-label="Add URL" disabled={addUrl.isPending} onClick={addRow}>
              <Plus className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
