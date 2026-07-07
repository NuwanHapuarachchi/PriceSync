import type {
  SkuWithPrices,
  AlertRead,
  PriceEventRead,
  JobStatus,
  RiskScore,
  RoutingDecision,
  HealthStatus,
  ScreenshotUrl,
  CrawlSchedule,
  CompetitorUrlRead,
} from "./types";

export interface ScheduleInput {
  name: string;
  sku_id?: string | null;
  geo?: string | null;
  frequency_type: "interval" | "daily";
  interval_minutes?: number | null;
  time_of_day?: string | null;
  enabled?: boolean;
}

// SS-5/F-2 fix: support VITE_API_URL for pointing frontend at cloud backend
const BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  // SEC-1: include API key header if configured
  const apiKey = import.meta.env.VITE_API_KEY;
  if (apiKey) {
    headers["X-API-Key"] = apiKey;
  }

  const res = await fetch(`${BASE}${path}`, {
    headers: { ...headers, ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// ── SKUs ──

export function fetchSkus(): Promise<SkuWithPrices[]> {
  return request("/skus");
}

export function createSku(payload: {
  internal_sku: string;
  product_name?: string;
  our_price?: number;
  target_geos?: string[];
  competitor_urls?: { domain: string; url: string; geo?: string }[];
}) {
  return request("/skus", { method: "POST", body: JSON.stringify(payload) });
}

export interface SkuUpdateInput {
  internal_sku?: string;
  product_name?: string;
  our_price?: number;
  target_geos?: string[];
}

export function updateSku(skuId: string, payload: SkuUpdateInput) {
  return request(`/skus/${skuId}`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteSku(skuId: string) {
  return request(`/skus/${skuId}`, { method: "DELETE" });
}

// ── Competitor URLs ──

export function fetchCompetitorUrls(skuId: string): Promise<CompetitorUrlRead[]> {
  return request(`/skus/${skuId}/urls`);
}

export function addCompetitorUrl(
  skuId: string,
  payload: { domain: string; url: string; geo?: string },
): Promise<CompetitorUrlRead> {
  return request(`/skus/${skuId}/urls`, { method: "POST", body: JSON.stringify(payload) });
}

export function updateCompetitorUrl(
  skuId: string,
  urlId: string,
  payload: { url?: string; geo?: string; active?: boolean },
): Promise<CompetitorUrlRead> {
  return request(`/skus/${skuId}/urls/${urlId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteCompetitorUrl(skuId: string, urlId: string): Promise<void> {
  return request(`/skus/${skuId}/urls/${urlId}`, { method: "DELETE" });
}

// ── Alerts ──

export function fetchAlerts(includeDismissed = false): Promise<AlertRead[]> {
  return request(`/alerts${includeDismissed ? "?include_dismissed=true" : ""}`);
}

export function dismissAlert(alertId: string, dismissed = true): Promise<AlertRead> {
  return request(`/alerts/${alertId}`, {
    method: "PATCH",
    body: JSON.stringify({ dismissed }),
  });
}

// ── Prices ──

export function fetchPriceHistory(skuId: string): Promise<PriceEventRead[]> {
  return request(`/prices/${skuId}/history`);
}

export function fetchScreenshotUrl(eventId: string): Promise<ScreenshotUrl> {
  return request(`/screenshots/${eventId}`);
}

// ── Jobs ──

export function triggerCrawl(payload: {
  sku_ids?: string[];
  all_active?: boolean;
}): Promise<JobStatus> {
  return request("/jobs/trigger", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchRecentJobs(limit = 50): Promise<JobStatus[]> {
  return request(`/jobs?limit=${limit}`);
}

export function fetchJobStatus(jobId: string): Promise<JobStatus> {
  return request(`/jobs/${jobId}`);
}

// ── ML ──

export function fetchRiskScores(): Promise<RiskScore[]> {
  return request("/ml/risk-scores");
}

export function fetchRoutingHistory(limit = 50): Promise<RoutingDecision[]> {
  return request(`/ml/routing-history?limit=${limit}`);
}

// ── Health ──

export function fetchHealth(): Promise<HealthStatus> {
  return request("/health");
}

// ── Schedules ──

export function fetchSchedules(): Promise<CrawlSchedule[]> {
  return request("/schedules");
}

export function createSchedule(payload: ScheduleInput): Promise<CrawlSchedule> {
  return request("/schedules", { method: "POST", body: JSON.stringify(payload) });
}

export function updateSchedule(
  id: string,
  payload: Partial<ScheduleInput>,
): Promise<CrawlSchedule> {
  return request(`/schedules/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function deleteSchedule(id: string): Promise<void> {
  return request(`/schedules/${id}`, { method: "DELETE" });
}

export function runScheduleNow(id: string): Promise<{ enqueued: number }> {
  return request(`/schedules/${id}/run-now`, { method: "POST" });
}
