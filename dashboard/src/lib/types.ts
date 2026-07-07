// ---------- Backend response types (match Pydantic schemas) ----------

export interface CompetitorUrlRead {
  id: string;
  domain: string;
  url: string;
  geo: string | null;
  active: boolean;
}

export interface SkuRead {
  id: string;
  internal_sku: string;
  product_name: string | null;
  our_price: number | null; // CORR-1: real undercut detection
  target_geos: string[] | null;
  created_at: string;
  competitor_urls: CompetitorUrlRead[];
}

export interface CompetitorPriceSummary {
  domain: string;
  url: string;
  price: number | null;
  currency: string | null;
  stock_status: string | null;
  shipping_cost: number | null;
  total_landed: number | null;
  geo: string | null;
  confidence: number | null;
  screenshot_url: string | null;
  price_event_id: string | null; // F-11: for evidence tab linking
  scraped_at: string | null;
  tier_used: number | null;
  proxy_type: string | null;
}

export interface SkuWithPrices {
  sku_id: string;
  internal_sku: string;
  product_name: string | null;
  our_price: number | null; // CORR-1
  target_geos: string[] | null;
  competitors: CompetitorPriceSummary[];
}

export interface CompetitorUrlRead {
  id: string;
  domain: string;
  url: string;
  geo: string | null;
  active: boolean;
}

export interface AlertRead {
  id: string;
  sku_id: string;
  alert_type: string;
  domain: string | null;
  our_price: number | null;
  competitor_price: number | null;
  diff_pct: number | null;
  dismissed: boolean;
  created_at: string;
}

export interface PriceEventRead {
  id: string;
  sku_id: string;
  domain: string;
  url: string;
  price: number | null;
  currency: string | null;
  price_usd: number | null;
  stock_status: string | null;
  shipping_cost: number | null;
  total_landed: number | null;
  geo: string | null;
  confidence: number | null;
  tier_used: number | null;
  proxy_type: string | null;
  scraped_at: string;
}

export interface JobStatus {
  job_id: string;
  status: string;
  message: string | null;
  tasks_enqueued: number;
  tasks_done: number; // OPS-1: progress tracking
  created_at?: number;
}


export interface CrawlSchedule {
  id: string;
  name: string;
  sku_id: string | null; // null = all active SKUs
  geo: string | null;
  frequency_type: "interval" | "daily";
  interval_minutes: number | null;
  time_of_day: string | null; // "HH:MM" UTC
  enabled: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  created_at: string;
}

export interface RiskScore {
  domain: string;
  block_rate: number;
  sample_size: number;
}

export interface RoutingDecision {
  id: string;
  block_risk: number | null;
  action: string;
  proxy_type: string;
  model_version: string | null;
  created_at: string;
  // Per-crawl proxy metadata (item 4) — joined from request_logs
  domain?: string | null;
  country?: string | null;
  tier_used?: number | null;
  http_status?: number | null;
  captcha?: boolean | null;
  exit_ip?: string | null;
  success?: boolean | null;
  error_type?: string | null;
  failure_owner?: string | null;
  failure_reason?: string | null;
}

export interface HealthStatus {
  status: string;
  environment?: string; // OPS-2: deep health check
  checks?: {
    database: string;
    redis: string;
  };
}

export interface ScreenshotUrl {
  url: string;
}

// ---------- UI display types ----------

export type Tier = "T1" | "T2" | "T3";
export type AlertSeverity = "critical" | "warning" | "info";
export type AlertUIType = "undercut" | "stockout" | "scrape_failure" | "price_spike";
export type SkuStatus = "healthy" | "undercut" | "stale" | "paused";

export interface SkuDisplay {
  id: string;
  code: string;
  title: string;
  minComp: number | null;
  maxComp: number | null;
  avgComp: number | null;
  ourPrice: number | null;
  delta: number | null;
  lastCheck: string | null;
  status: SkuStatus;
  competitors: number;
  competitorData: CompetitorPriceSummary[];
  targetGeos: string[] | null;
}

export interface AlertDisplay {
  id: string;
  type: AlertUIType;
  severity: AlertSeverity;
  skuId: string;
  title: string;
  message: string;
  createdAt: string;
  dismissed: boolean;
  domain: string | null;
}
