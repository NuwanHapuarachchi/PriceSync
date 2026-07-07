import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  fetchSkus,
  fetchAlerts,
  dismissAlert as dismissAlertApi,
  fetchPriceHistory,
  fetchScreenshotUrl,
  triggerCrawl as triggerCrawlApi,
  fetchJobStatus,
  fetchRecentJobs,
  fetchRiskScores,
  fetchRoutingHistory,
  fetchHealth,
  createSku as createSkuApi,
  deleteSku as deleteSkuApi,
  updateSku as updateSkuApi,
  fetchCompetitorUrls,
  addCompetitorUrl as addCompetitorUrlApi,
  updateCompetitorUrl as updateCompetitorUrlApi,
  deleteCompetitorUrl as deleteCompetitorUrlApi,
  type SkuUpdateInput,
  fetchSchedules,
  createSchedule as createScheduleApi,
  updateSchedule as updateScheduleApi,
  deleteSchedule as deleteScheduleApi,
  runScheduleNow as runScheduleNowApi,
  type ScheduleInput,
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
    ourPrice: sku.our_price,
    delta: sku.our_price != null && minComp != null ? minComp - sku.our_price : null,
    lastCheck: latestScrape,
    status,
    competitors: sku.competitors.length,
    competitorData: sku.competitors,
    targetGeos: sku.target_geos,
  };
}

// F-7 fix: added "stockout_opportunity" mapping
function mapAlertType(backendType: string): AlertUIType {
  const map: Record<string, AlertUIType> = {
    price_drop: "undercut",
    undercut: "undercut",
    stockout: "stockout",
    stockout_opportunity: "stockout",  // F-7: was unmapped, rendered as "price_spike"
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

  // SS-6/F-1 fix: values are now numbers from the backend (no more .toFixed crash)
  // but we still use Number() as a safety net for any edge cases
  const diffPct = alert.diff_pct != null ? Number(alert.diff_pct) : null;
  const compPrice = alert.competitor_price != null ? Number(alert.competitor_price) : null;

  const message = diffPct != null
    ? `${Math.abs(diffPct).toFixed(1)}% change — competitor: $${compPrice?.toFixed(2) ?? "?"}`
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
    queryFn: () => fetchAlerts(true),
    select: (data) => data.map(toAlertDisplay),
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

export function useScreenshotUrl(eventId: string | undefined) {
  return useQuery({
    queryKey: ["screenshot", eventId],
    queryFn: () => fetchScreenshotUrl(eventId!),
    enabled: !!eventId,
    staleTime: 60 * 60 * 1000,
    retry: false,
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

export function useRecentJobs(limit = 50) {
  return useQuery({
    queryKey: ["recentJobs", limit],
    queryFn: () => fetchRecentJobs(limit),
    refetchInterval: 5000,
    staleTime: 5000,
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

// F-4 fix: trigger crawl now polls job status and invalidates queries on completion
export function useTriggerCrawl() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { sku_ids?: string[]; all_active?: boolean }) =>
      triggerCrawlApi(payload),
    onSuccess: (data) => {
      toast.success(`Crawl started — ${data.tasks_enqueued} task(s) enqueued`);

      // Poll job status every 3 seconds until complete
      const jobId = data.job_id;
      const pollInterval = setInterval(async () => {
        try {
          const status = await fetchJobStatus(jobId);
          if (status.status === "completed") {
            clearInterval(pollInterval);
            toast.success(`Crawl completed — ${status.tasks_done ?? status.tasks_enqueued} task(s) done`);
            // Invalidate all data queries to refresh dashboard
            qc.invalidateQueries({ queryKey: ["skus"] });
            qc.invalidateQueries({ queryKey: ["alerts"] });
            qc.invalidateQueries({ queryKey: ["priceHistory"] });
            qc.invalidateQueries({ queryKey: ["riskScores"] });
            qc.invalidateQueries({ queryKey: ["routingHistory"] });
          } else if (status.status === "failed") {
            clearInterval(pollInterval);
            toast.error("Crawl failed — check worker logs for details");
            qc.invalidateQueries({ queryKey: ["skus"] });
          }
        } catch {
          clearInterval(pollInterval);
        }
      }, 3000);

      // Safety: stop polling after 5 minutes regardless
      setTimeout(() => clearInterval(pollInterval), 300_000);
    },
    onError: (error: Error) => {
      toast.error(`Crawl failed: ${error.message}`);
    },
  });
}

export function useCreateSku() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      internal_sku: string;
      product_name?: string;
      our_price?: number;
      target_geos?: string[];
      competitor_urls?: { domain: string; url: string; geo?: string }[];
    }) => createSkuApi(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["skus"] }),
  });
}

export function useUpdateSku() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ skuId, payload }: { skuId: string; payload: SkuUpdateInput }) =>
      updateSkuApi(skuId, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["skus"] }),
  });
}

// ── Competitor URLs ──

export function useCompetitorUrls(skuId: string | undefined) {
  return useQuery({
    queryKey: ["competitorUrls", skuId],
    queryFn: () => fetchCompetitorUrls(skuId!),
    enabled: !!skuId,
    staleTime: 15_000,
  });
}

export function useAddCompetitorUrl() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ skuId, payload }: {
      skuId: string;
      payload: { domain: string; url: string; geo?: string };
    }) => addCompetitorUrlApi(skuId, payload),
    onSuccess: (_data, { skuId }) => {
      qc.invalidateQueries({ queryKey: ["competitorUrls", skuId] });
      qc.invalidateQueries({ queryKey: ["skus"] });
    },
  });
}

export function useUpdateCompetitorUrl() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ skuId, urlId, payload }: {
      skuId: string;
      urlId: string;
      payload: { url?: string; geo?: string; active?: boolean };
    }) => updateCompetitorUrlApi(skuId, urlId, payload),
    onSuccess: (_data, { skuId }) => {
      qc.invalidateQueries({ queryKey: ["competitorUrls", skuId] });
      qc.invalidateQueries({ queryKey: ["skus"] });
    },
  });
}

export function useDeleteCompetitorUrl() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ skuId, urlId }: { skuId: string; urlId: string }) =>
      deleteCompetitorUrlApi(skuId, urlId),
    onSuccess: (_data, { skuId }) => {
      qc.invalidateQueries({ queryKey: ["competitorUrls", skuId] });
      qc.invalidateQueries({ queryKey: ["skus"] });
    },
  });
}

export function useDeleteSku() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (skuId: string) => deleteSkuApi(skuId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["skus"] }),
  });
}

// ── Schedules ──

export function useSchedules() {
  return useQuery({
    queryKey: ["schedules"],
    queryFn: fetchSchedules,
    staleTime: 15_000,
    retry: 2,
  });
}

export function useCreateSchedule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: ScheduleInput) => createScheduleApi(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
}

export function useUpdateSchedule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Partial<ScheduleInput> }) =>
      updateScheduleApi(id, payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
}

export function useDeleteSchedule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteScheduleApi(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
}

export function useRunScheduleNow() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => runScheduleNowApi(id),
    onSuccess: (data) => {
      toast.success(`Crawl started — ${data.enqueued} task(s) enqueued`);
      qc.invalidateQueries({ queryKey: ["schedules"] });
    },
    onError: (err: Error) => toast.error(`Run failed: ${err.message}`),
  });
}
