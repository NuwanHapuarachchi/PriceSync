// Mock data for pages where backend data is not yet available.
// Used by: Jobs, Proxy & ML (partial), Scrapers, Overview charts.

import type { Tier, AlertSeverity, SkuStatus } from "./types";

// ── Color helpers ──

export function statusColor(s: SkuStatus) {
  return {
    healthy: "bg-success/15 text-success border-success/30",
    undercut: "bg-destructive/15 text-destructive border-destructive/30",
    stale: "bg-warning/20 text-warning-foreground border-warning/40",
    paused: "bg-muted text-muted-foreground border-border",
  }[s];
}

export function severityColor(s: AlertSeverity) {
  return {
    critical: "bg-destructive/15 text-destructive border-destructive/30",
    warning: "bg-warning/20 text-warning-foreground border-warning/40",
    info: "bg-info/15 text-info border-info/30",
  }[s];
}

export function tierColor(t: Tier) {
  return {
    T1: "bg-success/15 text-success border-success/30",
    T2: "bg-info/15 text-info border-info/30",
    T3: "bg-chart-4/15 text-chart-4 border-chart-4/30",
  }[t];
}

export function jobStatusColor(s: "success" | "retry" | "failed") {
  return {
    success: "bg-success/15 text-success border-success/30",
    retry: "bg-warning/20 text-warning-foreground border-warning/40",
    failed: "bg-destructive/15 text-destructive border-destructive/30",
  }[s];
}

// ── Seed RNG for deterministic mock data ──

function seed(i: number) {
  return Math.sin(i * 9301 + 49297) * 0.5 + 0.5;
}

// ── Mock crawl jobs ──

export interface MockCrawlJob {
  id: string;
  skuCode: string;
  domain: string;
  tier: Tier;
  proxy: "Residential" | "ISP" | "Plan X";
  durationMs: number;
  status: "success" | "retry" | "failed";
  retries: number;
  startedAt: string;
  riskScore: number;
}

const domains = ["amazon.com", "newegg.com", "bestbuy.com", "mouser.com", "walmart.com", "bhphotovideo.com"];
const tiers: Tier[] = ["T1", "T2", "T3"];
const proxies: MockCrawlJob["proxy"][] = ["Residential", "ISP", "Plan X"];
const skuCodes = ["NVDA-RTX-4090", "AMD-7950X3D", "LG-C3-65", "SONY-WH1000XM5", "APP-MBP-14-M3P", "DJI-MINI-4-PRO", "GP-HERO12", "BOSE-QC-ULTRA", "DELL-XPS-15", "SAM-S24U", "MS-XBOX-X", "NIN-SW-OLED"];

export const mockJobs: MockCrawlJob[] = Array.from({ length: 40 }).map((_, i) => {
  const status: MockCrawlJob["status"] = i % 11 === 0 ? "failed" : i % 7 === 0 ? "retry" : "success";
  return {
    id: `job_${10234 + i}`,
    skuCode: skuCodes[i % skuCodes.length],
    domain: domains[i % domains.length],
    tier: tiers[i % 3],
    proxy: proxies[i % 3],
    durationMs: 200 + Math.floor(seed(i) * 3800),
    status,
    retries: status === "retry" ? 1 + (i % 2) : status === "failed" ? 3 : 0,
    startedAt: new Date(Date.now() - i * 1000 * 47).toISOString(),
    riskScore: +(seed(i) * 0.9 + 0.05).toFixed(2),
  };
});

// ── Mock overview time series ──

export const overviewSeries = Array.from({ length: 14 }).map((_, i) => ({
  d: new Date(Date.now() - (13 - i) * 86400000).toISOString().slice(5, 10),
  spend: +(20 + seed(i) * 60 + i * 0.8).toFixed(2),
  blocks: Math.floor(seed(i + 2) * 80 + 20),
  requests: 4000 + Math.floor(seed(i + 4) * 3000),
}));

// ── Mock proxy mix ──

export const proxyMix = Array.from({ length: 14 }).map((_, i) => ({
  d: new Date(Date.now() - (13 - i) * 86400000).toISOString().slice(5, 10),
  Residential: Math.floor(800 + seed(i) * 1200),
  ISP: Math.floor(600 + seed(i + 1) * 900),
  "Plan X": Math.floor(200 + seed(i + 2) * 500),
}));

// ── Mock tier stats ──

export const tierStats = [
  { tier: "T1 — curl_cffi", success: 94.2, p50: 380, p95: 1420, concurrency: 64, failures24h: 41 },
  { tier: "T2 — Playwright", success: 88.1, p50: 1820, p95: 5400, concurrency: 24, failures24h: 73 },
  { tier: "T3 — Camoufox", success: 81.7, p50: 3600, p95: 9200, concurrency: 8, failures24h: 28 },
];

// ── Mock block heatmap ──

export const blockHeatmap = domains.slice(0, 6).map((dom, di) =>
  Array.from({ length: 24 }).map((_, h) => ({
    domain: dom,
    hour: h,
    risk: +(seed(di * 24 + h) * 0.85 + 0.05).toFixed(2),
  })),
);

// ── Hardcoded KPIs (placeholders for data not yet in backend) ──

export const mockKpis = {
  spendToday: 184.32,
  blockRate: 6.8,
  savingsVsBaseline: 41.2,
  requests24h: 58_410,
};
