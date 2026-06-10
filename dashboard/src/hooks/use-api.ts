import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchSkus,
  fetchAlerts,
  dismissAlert as dismissAlertApi,
  fetchPriceHistory,
  triggerCrawl as triggerCrawlApi,
  fetchRiskScores,
  fetchRoutingHistory,
  fetchHealth,
  createSku as createSkuApi,
  deleteSku as deleteSkuApi,
} from "@/lib/api";
import type { SkuWithPrices, AlertRead, SkuDisplay, AlertDisplay, AlertSeverity, AlertUIType } from "@/lib/types";

// ── Transform backend data → UI display types ──

function toSkuDisplay(sku: SkuWithPrices): SkuDisplay {
  const prices = sku.competitors
    .map((c) => c.price)
    .filter((p): p is number => p != null);

  const minComp = prices.length > 0 ? Math.min(...prices) : null;
  const maxComp = prices.length > 0 ? Math.max(...prices) : null;
  const avgComp = prices.length > 0 ? prices.reduce((a, b) => a + b, 0) / prices.length : null;

  const latestScrape = sku.competitors
    .map((c) => c.scraped_at)
    .filter((s): s is string => s != null)
    .sort()
    .pop() ?? null;

  // Determine status heuristically
  const hasStaleData = latestScrape
    ? Date.now() - new Date(latestScrape).getTime() > 24 * 60 * 60 * 1000
    : true;

  let status: SkuDisplay["status"] = "healthy";
  if (sku.competitors.length === 0) status = "paused";
  else if (hasStaleData) status = "stale";

  return {
    id: sku.sku_id,
    code: sku.internal_sku,
    title: sku.product_name || sku.internal_sku,
    minComp,
    maxComp,
    avgComp,
    delta: null, // No "my price" in backend yet
    lastCheck: latestScrape,
    status,
    competitors: sku.competitors.length,
    competitorData: sku.competitors,
  };
}

function mapAlertType(backendType: string): AlertUIType {
  const map: Record<string, AlertUIType> = {
    price_drop: "undercut",
    undercut: "undercut",
    stockout: "stockout",
    scrape_failure: "scrape_failure",
    price_spike: "price_spike",
  };
  return map[backendType] || "price_spike";
}

function mapAlertSeverity(type: AlertUIType): AlertSeverity {
  switch (type) {
    case "undercut": return "critical";
    case "scrape_failure": return "warning";
    case "stockout": return "warning";
    case "price_spike": return "info";
    default: return "info";
  }
}

function toAlertDisplay(alert: AlertRead): AlertDisplay {
  const uiType = mapAlertType(alert.alert_type);
  const severity = mapAlertSeverity(uiType);

  const titleMap: Record<AlertUIType, string> = {
    undercut: `Competitor undercut${alert.domain ? ` on ${alert.domain}` : ""}`,
    stockout: `Out of stock${alert.domain ? ` at ${alert.domain}` : ""}`,
    scrape_failure: `Scrape failure${alert.domain ? ` on ${alert.domain}` : ""}`,
    price_spike: `Price spike${alert.domain ? ` on ${alert.domain}` : ""}`,
  };

  const message = alert.diff_pct != null
    ? `${Math.abs(alert.diff_pct).toFixed(1)}% change — competitor: $${alert.competitor_price?.toFixed(2) ?? "?"}`
    : `Alert triggered${alert.domain ? ` for ${alert.domain}` : ""}`;

  return {
    id: alert.id,
    type: uiType,
    severity,
    skuId: alert.sku_id,
    title: titleMap[uiType],
    message,
    createdAt: alert.created_at,
    dismissed: alert.dismissed,
    domain: alert.domain,
  };
}

// ── React Query hooks ──

export function useSkus() {
  return useQuery({
    queryKey: ["skus"],
    queryFn: fetchSkus,
    select: (data) => data.map(toSkuDisplay),
    staleTime: 30_000,
    retry: 2,
  });
}

export function useSkusRaw() {
  return useQuery({
    queryKey: ["skus"],
    queryFn: fetchSkus,
    staleTime: 30_000,
    retry: 2,
  });
}

export function useAlerts() {
  return useQuery({
    queryKey: ["alerts"],
    queryFn: fetchAlerts,
    select: (data) => data.map(toAlertDisplay),
    staleTime: 15_000,
    retry: 2,
  });
}

export function useAlertsRaw() {
  return useQuery({
    queryKey: ["alerts"],
    queryFn: fetchAlerts,
    staleTime: 15_000,
    retry: 2,
  });
}

export function usePriceHistory(skuId: string | undefined) {
  return useQuery({
    queryKey: ["priceHistory", skuId],
    queryFn: () => fetchPriceHistory(skuId!),
    enabled: !!skuId,
    staleTime: 60_000,
  });
}

export function useRiskScores() {
  return useQuery({
    queryKey: ["riskScores"],
    queryFn: fetchRiskScores,
    staleTime: 60_000,
    retry: 1,
  });
}

export function useRoutingHistory(limit = 50) {
  return useQuery({
    queryKey: ["routingHistory", limit],
    queryFn: () => fetchRoutingHistory(limit),
    staleTime: 60_000,
    retry: 1,
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    staleTime: 10_000,
    refetchInterval: 30_000,
  });
}

// ── Mutations ──

export function useDismissAlert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (alertId: string) => dismissAlertApi(alertId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["alerts"] }),
  });
}

export function useTriggerCrawl() {
  return useMutation({
    mutationFn: (payload: { sku_ids?: string[]; all_active?: boolean }) =>
      triggerCrawlApi(payload),
  });
}

export function useCreateSku() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      internal_sku: string;
      product_name?: string;
      target_geos?: string[];
      competitor_urls?: { domain: string; url: string; geo?: string }[];
    }) => createSkuApi(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["skus"] }),
  });
}

export function useDeleteSku() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (skuId: string) => deleteSkuApi(skuId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["skus"] }),
  });
}
