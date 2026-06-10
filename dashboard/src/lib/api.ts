import type {
  SkuWithPrices,
  AlertRead,
  PriceEventRead,
  JobStatus,
  RiskScore,
  RoutingDecision,
  HealthStatus,
} from "./types";

const BASE = "/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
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
  target_geos?: string[];
  competitor_urls?: { domain: string; url: string; geo?: string }[];
}) {
  return request("/skus", { method: "POST", body: JSON.stringify(payload) });
}

export function deleteSku(skuId: string) {
  return request(`/skus/${skuId}`, { method: "DELETE" });
}

// ── Alerts ──

export function fetchAlerts(): Promise<AlertRead[]> {
  return request("/alerts");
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

export function fetchLatestPrices(): Promise<SkuWithPrices[]> {
  return request("/prices/latest");
}

// ── Jobs ──

export function triggerCrawl(payload: {
  sku_ids?: string[];
  all_active?: boolean;
}): Promise<JobStatus> {
  return request("/jobs/trigger", { method: "POST", body: JSON.stringify(payload) });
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

// ── Proxy ──

export function fetchProxyUsage(): Promise<Record<string, unknown>> {
  return request("/proxy/usage");
}

// ── Health ──

export function fetchHealth(): Promise<HealthStatus> {
  return request("/health");
}
