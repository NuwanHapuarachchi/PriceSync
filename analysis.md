# PriceSync — Full End-to-End Audit & Analysis

> Audit date: 2026-06-11 · Target: Grand Final demo July 12, 2026 (~4.5 weeks; ~2 weeks of build time budgeted)
> Scope: entire repo at `ProxyMaze_TBF` — API, scrapers/proxy stack, Celery workers, ML pipeline, React dashboard (Lovable), infra/Terraform/Docker, CI — plus a review of `implementation_plan.md`.
> Purpose: this document is written to be handed to an AI coding agent to fix the issues. Every finding has file:line references and a concrete fix.

---

## 0. Executive Summary — Read This First

The codebase is far more complete than the implementation plan suggests (the plan is stale — see §1). The architecture is sound and the env-var plumbing is unusually clean. **But the product as deployed today cannot do its core job.** Five independent showstoppers mean a real end-to-end crawl → price → alert → dashboard demo would fail right now:

| # | Showstopper | Where | Effect |
|---|---|---|---|
| SS-1 | **Playwright & Camoufox are not installed anywhere** — not in `requirements.txt`, not in `Dockerfile.worker` | requirements.txt, Dockerfile.worker | Tier 2/3 scrapers return `success=False, error="not installed"` in every environment. The 3-tier fallback story is fiction; only tier-1 curl_cffi works. Amazon & Mouser (tier-hinted to 2) fail 100% of the time. |
| SS-2 | **Dispatcher only escalates on `captcha_detected`** | scrapers/dispatcher.py:62-64 | Timeouts, 403/429/503, connection resets, "not installed" errors → loop `break`s, no fallback ever happens. The tier chain only works for the narrow case of a recognized CAPTCHA keyword. |
| SS-3 | **Tier 2/3 proxy auth is broken two ways** — creds passed in URL userinfo (Playwright ignores it) and Torch geo/session params appended after the *password* | playwright_scraper.py:86, camoufox_scraper.py:55, proxy/proxy_builder.py:16,30-34 | Even once browsers are installed, tiers 2/3 get HTTP 407 from the proxy gateway, and geo-targeting/sticky sessions likely never reach Torch at all. |
| SS-4 | **Price parser fabricates prices** — currency symbol is optional in the regex and it scans raw full-page HTML | normalizer/price_parser.py:5-19, extractors/generic.py:7 | First bare number in `<head>` (viewport width, "HTML5", script versions) becomes a confident "USD price" and is written to the DB. Worst possible failure mode for a pricing product: plausible-looking wrong data. |
| SS-5 | **Local frontend literally cannot reach the cloud backend** — API base is relative `/api/v1` with a Vite proxy hardcoded to `localhost:8000`; no `VITE_API_URL` support | dashboard/src/lib/api.ts:11, dashboard/vite.config.ts:15-17 | The team's stated test setup (frontend local, backend EC2) does not work without hand-editing source. |

And one data-shape bug that detonates exactly at the demo moment:

| SS-6 | **Pydantic v2 serializes `Decimal` as JSON strings; frontend treats them as numbers** | api/schemas/*.py vs dashboard/src/lib/types.ts, use-api.ts:90 | The first real `price_drop` alert crashes the alerts query (`"19.99".toFixed is not a function`) → Alerts page errors and Overview shows "No active alerts" — during the undercut demo. |

Everything else in this document matters, but if only these six get fixed, you have a working demo. If they don't, nothing else matters.

**Answers to the two strategic questions:**

- **EC2 vs ECS: stay on EC2 + docker-compose. Do not migrate.** ECS/Fargate is the worst case for 3 GB browser images (cold image pulls, big RAM-per-task pricing), the migration is 3–5 days of pure overhead with zero demo-visible benefit, and your scale (4-hourly crawls, small SKU set) has no autoscaling story. Spend ~1.5 days hardening EC2 instead (see §7.3). Telling judges "ECS is the post-demo scaling path using these same images" is a perfectly good story.
- **Bedrock / self-supervised training: drop it — it's not needed and doesn't fit.** The current code is a plain supervised XGBoost binary classifier (`ml/model.py`) on tabular request logs. There is no text-generation or embedding component, so Bedrock doesn't map to this problem at all. The property the team wanted from "self-supervised" — free labels — you already have: every crawl self-labels via `extraction_success`. The real ML problems are target leakage and train/serve skew (§5), which make the current model useless in production regardless of where it's trained. Fix those; keep sklearn/XGBoost on the worker box.

---

## 1. Review of `implementation_plan.md` — What's Stale, What's Still Valid, What It Missed

The plan is a decent earlier-state audit, but the codebase has moved. **Hand an AI this document, not that one** — about a third of its items are already fixed and it misses all six showstoppers.

### 1.1 Plan items now FIXED (do not re-fix)

| Plan ID | Item | Evidence |
|---|---|---|
| B1 | pagination missing `Depends()` | api/routers/prices.py:16 now `Depends(pagination)` — correct |
| S7 | MD5 screenshot naming | playwright_scraper.py:29 now SHA-256 |
| S9 | f-string SQL `lookback_days` | ml/features.py:72 now uses bound param `MAKE_INTERVAL(days => :lookback_days)` |
| §1.2 "Dashboard skeletal (2 components)" | Stale | Dashboard now has 8 Lovable pages (Overview, Skus, SkuDetail, Alerts, Jobs, Proxy, Scrapers, Settings) — but several render **mock data** (see §6.2), which is a different, worse problem |
| §4 "7 tests, ~5% coverage" | Stale | ~20 unit test files now exist, including most of the plan's §5.1 proposed list (extractors, parsers, session manager, schemas, captcha detection, dispatcher) |
| C5 | No Celery retry | Partially fixed: crawl task has `max_retries=3, default_retry_delay=30` (crawl.py:159-164). Still missing: `acks_late`, retries on other tasks |
| B10 | $50 hardcoded alert threshold | Changed: now a relative 5% threshold (alert_engine.py:36) — but still hardcoded and the undercut semantics are wrong (§2 CORR-1) |
| S3 | "changeme" defaults | Partially fixed: a `model_validator` (config.py:37-50) rejects defaults **only when `ENVIRONMENT=production`** — and the deployed box runs `ENVIRONMENT=dev` (Terraform `env = "dev"`), so the guard never fires (§7 H1) |
| S8 | No URL validation (SSRF) | Partially fixed: api/schemas/sku.py:15-33 validates scheme + blocks private IP literals. Remaining gap: hostnames resolving to private IPs (DNS rebinding) aren't checked — acceptable risk for MVP |

### 1.2 Plan items STILL VALID (confirmed present)

- S1 (no auth — now compounded by port 8000 open to 0.0.0.0/0), S2 (CORS `["*"]` + credentials), S12 (boto3 client per request), B4 (N+1 in list_skus), B5/B7 (split DB engine setup between crawl.py and api.database), C1 (asyncio.run per task), C2 (print() in ml/trainer.py), C3 (module-level Predictor singleton), A5 (shallow health check), A6 (in-memory job status), B8 (USD-only price parser — actually worse, see SS-4), playwright-stealth absent.
- B9 (camoufox http_status) is now *worse than missing*: it's **hardcoded to 200** (camoufox_scraper.py:79) — error pages are reported as successes and poison ML training data.

### 1.3 What the plan MISSED entirely

All six showstoppers (§0), the ML target leakage / train-serve skew (§5), the IMDS hop-limit issue that breaks S3 from containers on EC2 (§7 C3), the `.env.example` localhost values breaking `docker compose up` (§7 C1), the cascade-delete bug that bricks `/alerts` (§2 BUG-1), the Decimal-as-string frontend crash (§6 F-1), and the mock-data-presented-as-real risk on three dashboard pages (§6.2).

### 1.4 Plan feasibility verdict for 2 weeks

The plan's proposed execution order ("fix bugs → write comprehensive test suite → security → quality") is **wrong for the time remaining**. Writing the full §5 test suite is no longer the bottleneck (most files exist) and comprehensive coverage is not what wins the demo. The right order is: showstoppers → demo-path correctness → security minimum → polish (see §8). The plan's §6.1 demo-critical list and §6.3 scoring suggestions (customer discovery artifact, live proxy request on screen, ML routing visualization, proxy cost breakdown) remain excellent and are incorporated in §8.

---

## 2. Backend API Findings (`api/`)

### Critical

**SEC-1. No authentication on any endpoint, with port 8000 open to the internet.**
All routers; api/main.py has no auth middleware; infra opens 8000 to `0.0.0.0/0` (infra/modules/compute/main.tf:36-41). Anyone can `DELETE /api/v1/skus/{id}`, trigger unbounded crawls via `POST /api/v1/jobs/trigger {"all_active": true}` (each call burns paid residential proxy bandwidth), read proxy billing (`/proxy/usage`), and mint presigned S3 URLs. `settings.secret_key` exists but is used nowhere.
**Fix:** one `X-API-Key` header dependency checked against `settings.secret_key`, applied via `app.include_router(..., dependencies=[Depends(require_api_key)])` for all routers except health. Frontend: add the header in `dashboard/src/lib/api.ts` `request()` from `import.meta.env.VITE_API_KEY`. ~30 lines total. Also tighten the security group to team IPs (§7 H2).

**SEC-2. CORS wildcard + credentials.** api/main.py:9-15: `allow_origins=["*"]` with `allow_credentials=True`. Works today only because no credentials are sent.
**Fix:** explicit origin list from settings (e.g. `CORS_ORIGINS=http://localhost:5173,...`), `allow_credentials=False`.

### High

**BUG-1. Deleting a SKU that has alerts permanently bricks `GET /alerts` (500).**
Chain: `Sku.alerts`/`Sku.price_events` relationships (api/models/sku.py:24-25) have no cascade and the FKs in migration 001 are nullable with no `ondelete` (migrations/versions/001_initial_schema.py:36,47,103). `db.delete(sku)` (skus.py:100) NULLs out `alerts.sku_id` on orphaned rows → `AlertRead.sku_id: UUID` (non-optional, api/schemas/alert.py:12) → Pydantic `ResponseValidationError` → **every subsequent `GET /api/v1/alerts` 500s**.
**Fix:** migration adding `ondelete="CASCADE"` + `nullable=False` on those FKs, and `cascade="all, delete-orphan"` on the relationships. (Also fixes the model-vs-migration nullability drift, CON-1 below.)

**BUG-2. N+1 query in `list_skus`, doubled by `/prices/latest`.**
api/routers/skus.py:53-61 runs one `SELECT ... LIMIT 1` per competitor URL in a loop; api/routers/prices.py:31-35 calls `list_skus()` directly (duplicate endpoint). 50 SKUs × 5 URLs = 251 queries per dashboard refresh — and `price_events.competitor_url_id` **has no index at all** (the hottest column in the schema).
**Fix:** single `DISTINCT ON (competitor_url_id) ... ORDER BY competitor_url_id, scraped_at DESC` query; add `Index("ix_price_events_curl_scraped", "competitor_url_id", "scraped_at")` to model + migration.

**CORR-1. "Undercut" alerts are mislabeled — there is no real undercut detection.**
api/services/alert_engine.py:34-46. The system has no concept of *our* price (`Sku` has no `our_price` column). What ships is competitor self-price-drop detection, yet line 41 stores the competitor's *previous* price into `Alert.our_price` — the dashboard will display a fabricated "our price". The `sku` is fetched at line 17 and never used. Threshold is hardcoded `Decimal("5")` %.
**Fix:** add `our_price Numeric` to `skus` (tiny migration + field on create/update API + SKU form), implement true undercut (`competitor_price < sku.our_price`), keep the price-drop alert but rename its fields honestly (`prev_price`/`new_price`), move threshold to settings. This is the headline demo feature — a judge asking "where does our price come from?" currently exposes it.

**CORR-2. Stockout alerts have no dedup — alert spam.**
alert_engine.py:49-57: every scheduled re-crawl of an out-of-stock URL creates a new `stockout_opportunity` alert; with the 4-hourly beat task one OOS competitor floods the alert feed.
**Fix:** skip insert if a non-dismissed `stockout_opportunity` alert exists for the same `(sku_id, domain)`.

**CORR-3. Unknown currency silently treated as USD at rate 1.0.**
api/services/price_normalizer.py:16: `FX_TO_USD.get(cur, Decimal("1"))` — ¥15,000 becomes $15,000 and feeds the alert math. Table covers only USD/GBP/EUR/SGD.
**Fix:** return `None` for unknown currencies (store event with null `price_usd`) and log a warning.

**OPS-1. Job status is an in-memory dict, written once, never updated — and prod runs 2 uvicorn workers.**
api/routers/jobs.py:14,44,50 + docker-compose.prod.yml `--workers 2`. Three failure modes: (1) restart → all job IDs 404; (2) with 2 workers, `GET /jobs/{id}` 404s ~50% of the time (POST landed in the other process) — this will look like a frontend bug during the local-frontend/cloud-backend testing phase; (3) status never transitions from `"enqueued"`; Celery task IDs from `.delay()` are discarded, so the dashboard job spinner can never complete.
**Fix (MVP-sized):** store `{status, tasks_total, tasks_done}` in a Redis hash with TTL; pass `job_id` into `crawl_sku_competitor` and `HINCRBY` a done-counter at task end; derive status in `GET /jobs/{id}`. ~25 lines. This also enables the dashboard's live-crawl polling moment (§6 F-4).

### Medium

- **CON-1. Model vs migration nullability drift.** `competitor_urls.sku_id`, `price_events.sku_id`, `alerts.sku_id` non-nullable in ORM, nullable in migration (001:36,47,103). Root cause of BUG-1's silent orphaning. Fix together with BUG-1.
- **CON-2. Index drift.** `ix_price_events_sku_scraped`, `ix_request_logs_domain_proxy` exist only in the migration, not in models' `__table_args__` — future autogenerate will try to drop them. And the two hottest queries (latest-event-per-URL, prev-event lookup in alert_engine.py:22-31) filter on unindexed `price_events.competitor_url_id`.
- **SEC-3. Alert prev-event query has no ordering guard.** alert_engine.py:22-31 lacks `scraped_at <= event.scraped_at` — with concurrent workers the "previous" event can be a newer one → inverted/missed alerts. One-line fix.
- **BUG-3. Screenshot endpoint 500s without AWS creds.** api/routers/screenshots.py:20-37: the `local://` fallback is dead code (gated on bucket name, which has a truthy default `pricesync-evidence-dev` in config.py:29); `NoCredentialsError` is not a `ClientError` → unhandled 500. Also S12: boto3 client rebuilt per request. Fix: module-level client, catch `BotoCoreError`, gate fallback on creds.
- **BUG-4. `routing_history` drops legitimate 0.0 risk scores.** api/routers/ml.py:30-44: `float(d.block_risk) if d.block_risk else None` — `Decimal("0")` is falsy → renders null. Use `is not None`. Also add `limit: int = Query(50, ge=1, le=500)` and response models.
- **OPS-2. Health check is `{"status": "ok"}` unconditionally.** api/routers/health.py:6-8. Add DB `SELECT 1` + Redis `ping()` with short timeouts, return 503 with per-dependency status. Needed for compose healthchecks (§7 M3) and the demo "is it up" check.

### Low

- `GET /prices/latest` duplicates `GET /skus` via a cross-router function call (prices.py:31-35) — extract a service function or delete the endpoint (frontend never calls it).
- No pagination on `GET /skus` / `GET /alerts`; alerts capped at hardcoded 100 in alert_engine.py:64.
- No unique constraint on `skus.internal_sku` — double-clicking "create" duplicates rows.
- `CompetitorPriceSummary.screenshot_url` (api/schemas/sku.py:74) is never populated, and the summary lacks `price_event_id`, so screenshots are unreachable from the list view. The Evidence tab needs this (§6).
- `/proxy/usage` propagates Torch API outages as raw 500s — wrap in try/except → 502.
- `pgcrypto` extension created but UUID PKs have no `server_default=gen_random_uuid()` — raw SQL seed scripts for the demo will fail on NULL PKs.

---

## 3. Scraper / Proxy / Extractor / Normalizer Findings

### Critical

**SCR-1 (= SS-1). Playwright & Camoufox not installed.**
requirements.txt has neither; Dockerfile.worker installs only requirements.txt — no `playwright install`, no `camoufox fetch`, no browser system deps. Both scrapers lazily catch ImportError and return failure (playwright_scraper.py:56-64, camoufox_scraper.py:30-38).
**Fix (Dockerfile.worker):**
```dockerfile
RUN pip install playwright "camoufox[geoip]" && \
    playwright install --with-deps chromium && \
    python -m camoufox fetch
```
Pin versions in requirements.txt. Expect the worker image to grow ~2.5–3 GB → requires the EBS volume fix (§7 H4). Add a worker startup check that asserts tier-2/3 importability so this can never silently regress.

**SCR-2 (= SS-2). Dispatcher escalates only on `captcha_detected`.**
scrapers/dispatcher.py:62-64: `if result.captcha_detected and tier < MAX: continue; break`. Timeouts, connection errors, HTTP 403/429/503, ImportError results → immediate break.
**Fix:** escalate on `not result.success` generally (optionally short-circuit permanent errors like DNS failure); treat 403/429/503 explicitly as escalation triggers.

**SCR-3 (= SS-3a). Playwright/Camoufox proxy auth passed in URL userinfo — browsers ignore it.**
playwright_scraper.py:86, camoufox_scraper.py:55: `proxy={"server": "http://user:pass@host:port"}`. Playwright requires `{"server": "http://host:port", "username": ..., "password": ...}`. As written every tier-2/3 request gets HTTP 407.
**Fix:** have `proxy_builder` return structured parts (server/username/password) and build the Playwright proxy dict from them.

**SCR-4 (= SS-3b). Torch geo/session params appended after the password.**
proxy/proxy_builder.py:16,30-34 produces `http://USER:PASS:country-US:session-ab12@host:port` — in URL userinfo everything after the first `:` is the password, so the gateway receives password `PASS:country-US:session-ab12`. Virtually every residential provider encodes targeting in the **username** (`USER-country-US-session-ab12:PASS` style).
**Fix:** check Torch Labs' docs for their exact format and move the `country-`/`session-` parts to the username (URL-quote the username too — currently only the password is quoted). **This must be verified with a real Torch request early — it gates the entire geo/sticky story.**

**SCR-5 (= SS-4). Price parser fabricates prices from raw HTML.**
normalizer/price_parser.py:5-8: the `$|USD|US$` prefix is wrapped in `(?:...)?` — optional — and the number alternation matches bare `[0-9]{1,3}`. extractors/generic.py:7 feeds the **entire HTML document** in. First match is typically garbage from `<head>` (viewport `1280`, "HTML5", script version numbers) → confident fake `(price, "USD")`. Every site extractor falls through to this on a regex miss, and the confidence scorer only penalizes `price is None`, not wrong prices.
**Fix:** (1) make the currency symbol **mandatory**; (2) require 2-decimal or comma-grouped forms; (3) extract from visible text / targeted DOM nodes via selectolax (already a dependency), not raw HTML.

### High

**SCR-6. Amazon's real CAPTCHA page is not detected by any tier.**
Signal lists at cffi_scraper.py:11-18, playwright_scraper.py:13-20, camoufox_scraper.py:10-16. Amazon's interstitial ("Enter the characters you see below…") matches none of them and returns HTTP 200 → tier 1 reports success, extractor runs on the challenge page, SCR-5 fabricates a price. The three lists also diverge from each other (tier 3 lacks `g-recaptcha`; tier 2 lacks `blocked`; tier 1 lacks `just a moment`).
**Fix:** one shared `captcha_signals.py` module used by all tiers; add Amazon signals (`"enter the characters you see below"`, `"api-services-support@amazon.com"`, `opfcaptcha`).

**SCR-7. Abort death-spiral in risk routing.**
proxy/router.py:54-56 + workers/tasks/crawl.py:33: abort fires at risk ≥ 0.85; `_fallback_risk` uses the 7-day failure rate; aborted attempts are themselves logged as failures → once a domain crosses 0.85, every future attempt aborts forever (no decay/exploration).
**Fix:** exclude aborted attempts from the prior, cap fallback risk below the abort threshold, or add a 1-in-N epsilon probe.

**SCR-8. `isp_sticky` never actually uses ISP proxies, and labels lie.**
`build_isp_proxy` (proxy_builder.py:40-42) has **zero callers** — the ISP decision routes through the residential host (playwright_scraper.py:71). Worse, dispatcher.py:59 overwrites `result.proxy_type` with the router's *decision* label even when a different proxy actually served the request — poisoning `request_logs`/`ml_routing_decisions` training labels.
**Fix:** route `isp_sticky` through `build_isp_proxy`; record the proxy type actually used.

**SCR-9. Sticky sessions are never retired on block.**
session_manager.py:50-51 `retire()` has zero production callers (only the unit test). A burned sticky IP keeps being reused for up to 50 requests / 60 min.
**Fix:** in the dispatcher, call `retire(domain, geo)` whenever a sticky-tier result has `captcha_detected` or a hard-block status.

**SCR-10. Site extractors won't match current markup.**
- amazon.py:5,13 — captures only `a-price-whole` (drops cents); ignores the standard `a-offscreen` span; matches the first price on the page (can be a carousel item). Fix: prefer `span.a-offscreen` within the buybox (`#corePriceDisplay_desktop_feature_div`).
- bestbuy.py:5 — regex expects `$` immediately after the element; real markup nests it in a child span, and the 2024+ redesign changed classes. Fix: parse BestBuy's embedded hydration JSON or JSON-LD.
- newegg.py:26-38 — **`payload.get("offers")` raises AttributeError on list/`@graph` JSON-LD** (only JSONDecodeError/TypeError/ValueError are caught) → the exception propagates into the crawl task and triggers Celery retries for a parse problem. Also one bad script aborts scanning of later valid scripts, and the `price-current` fallback regex doesn't match Newegg's actual `$<strong>599</strong><sup>.99</sup>` structure. Fix: handle list payloads, move try inside the loop, add AttributeError to except.
- mouser.py:6-13 — placeholder-grade (`data-price` is a guessed attribute; Mouser has Akamai + tiered price-break tables). Honestly de-scope Mouser for the demo or invest real time.
**These selectors must be validated against live pages through the proxies early — this is the highest-uncertainty work in the project.**

**SCR-11. Zero stealth in tier 2.**
playwright_scraper.py:84-100: headless Chromium with `navigator.webdriver=true`, `Sec-CH-UA` reporting `HeadlessChrome` while the UA claims Chrome/124-on-Windows, Linux platform leak in containers, no timezone/locale alignment with proxy geo. Akamai-protected targets (Newegg, BestBuy) will fingerprint it trivially, so tier 2 buys almost nothing over tier 1 and all pressure lands on Camoufox.
**Fix:** add `playwright-stealth` (or rebrowser/patchright), launch `channel="chrome"` if feasible, align timezone/locale/viewport with the session geo.

### Medium

- **SCR-12.** Silent no-proxy fallback: with empty Torch creds (the config default), tier 1 scrapes **directly from the host IP** with no warning (cffi_scraper.py:27-30) — and the deployed EC2 `.env` is missing Torch creds (§7 H1), so this is the *current production behavior*. Burns the EC2 IP against Amazon; also the exact thing the competition is about avoiding. Fix: warn loudly or refuse in production when creds are absent.
- **SCR-13.** Camoufox hardcodes `http_status=200` (camoufox_scraper.py:79) and treats any non-CAPTCHA page as success — 404/500 pages become "successful" scrapes feeding SCR-5 and poisoning ML data. Capture the real `page.goto()` response status.
- **SCR-14.** `_upload_screenshot` (playwright_scraper.py:28-46): with no bucket configured it returns the S3 key **without uploading** (DB then points to a nonexistent object); when configured, the synchronous `put_object` runs inside the scrape `try` block — an upload failure converts a good page load into a failed scrape (this combines with the IMDS issue §7 C3 to kill all tier-2 scrapes on EC2). Fix: separate try/except for upload (evidence failure ≠ scrape failure), return `None` when not uploaded, `asyncio.to_thread` the call, module-level client.
- **SCR-15.** SessionManager races: GET-then-SETEX in `get_or_create` (two workers can mint different sessions for the same domain/geo — sticky guarantee broken at the moment it matters), read-modify-write `increment` loses updates, and a `-1/-2` TTL re-pins the session to 1 second (session_manager.py:18-48). Fix: `SET NX` + `KEEPTTL`/hash with `HINCRBY`. (Redis-backed sharing across workers is otherwise correctly designed.)
- **SCR-16.** stock_parser.py:21-28 and shipping_parser.py:11-12 scan the full HTML: "out of stock" in a recommendations carousel marks the product OOS; a site-wide "Free shipping over $35" banner returns 0.0 shipping. Scope both to the extracted offer/buybox region or prefer schema.org structured data.
- **SCR-17.** Tier-1 CAPTCHA keywords `"blocked"`/`"access denied"` false-positive on normal pages (ad-block detection JS, product text) → unnecessary escalation + polluted `captcha_signal` training column (cffi_scraper.py:16-17). Require status-code corroboration for generic keywords.
- **SCR-18.** Manual `Accept-Language`/`Accept-Encoding` headers on top of `impersonate="chrome124"` perturb curl_cffi's carefully-ordered fingerprint headers (cffi_scraper.py:37-40). Drop the manual `Accept-Encoding`.

### Low

- Registry does no domain normalization (registry.py:11-12) — works only because the sole caller passes tldextract's `registered_domain`; normalize inside `get_extractor`.
- Dead/contradictory code: `abort: 1.01` threshold and `PROXY_TYPE_MAP` unused in router.py; `slow_down` action applies no delay anywhere; `residential_sticky_camoufox` branch unreachable.
- Confidence scorer: tier-3 gets +0.05 unconditionally (the tier most likely serving a soft-block page); `if ... and price:` treats a legitimate $0.00 as falsy.
- tldextract fetches the public-suffix list from the network on first use — pin/bundle the snapshot for offline demo resilience (`TLDEXTRACT_CACHE`).

---

## 4. Workers / Celery Findings (`workers/`)

### High

**WRK-1. Crawl exceptions skip the `request_log` write — silently, and exactly the failures the ML model needs.**
workers/tasks/crawl.py: the `RequestLog` is only added at line 106 after extraction; if the extractor raises (e.g. Newegg AttributeError, SCR-10), or feature-building/dispatch raises, no log row is written, the task retries 3× and fails into a result backend nobody reads — zero logging, zero alerting.
**Fix:** write the request_log in an except/finally path with `extraction_success=False` and a real `error_type`; add `logger.exception` and a Celery `task_failure` signal handler.

**WRK-2. Retry is non-idempotent after partial success.**
crawl.py:144-147: `db.commit()` then `evaluate_alerts()` (which itself commits inside the service, alert_engine.py:60). If alert evaluation raises, `self.retry` re-runs the whole crawl → duplicate PriceEvent/RequestLog/MlRoutingDecision, and the duplicate event makes the price-drop logic compare an event against its own twin.
**Fix:** single transaction (move alert eval before commit and remove the inner commit), or dispatch alerts as a separate task post-commit and make it re-delivery-tolerant.

**WRK-3. Thundering herd in `enqueue_all_due_checks`.**
crawl.py:172-187: every active URL enqueued at once every 4 h; no jitter, no per-domain rate limit, no in-flight dedup; a worker outage → double enqueue of the full set.
**Fix:** per-domain `countdown` stagger or Celery `rate_limit`; a Redis in-flight key per `competitor_url_id`.

**WRK-4. Two DB engines per worker process; inconsistent session management.**
crawl.py:24-25 creates its own engine + sessionmaker, while importing `api.models` also instantiates `api/database.py`'s engine; alerts.py:3 uses `api.database.SessionLocal`. Two pools per process, two sources of truth.
**Fix:** one shared `get_engine()`/SessionLocal used by API and workers.
Related: `evaluate_alerts_task` in alerts.py is **dead code** (nothing calls `.delay()` on it); crawl calls the engine synchronously.

### Medium

- **WRK-5.** `asyncio.run(dispatch(...))` per task (crawl.py:73) — new event loop + full Playwright runtime + Chromium launch/teardown per URL under prefork. Acceptable for MVP scale; for the demo, prefer reliability over refactor — but cap worker `--concurrency` at 2 (see §7 H5) because each child can hold a browser.
- **WRK-6.** No `task_routes`/queues: 2-second alert tasks, 60-second browser crawls, and multi-minute retrains share one `celery` queue at concurrency 2-4 — the 02:00 retrain blocks crawl capacity. Define `crawl`/`ml` queues if time permits.
- **WRK-7.** Result backend configured, results never read, no `task_ignore_result=True` — every crawl writes a 24 h result key to a 555 MB ElastiCache node that also holds the broker, RedBeat schedule, and proxy sessions. Set `task_ignore_result = True` and `result_expires = 3600`.
- **WRK-8.** `acks_late` unset — tasks are lost if a worker is OOM-killed mid-crawl (plausible given browser memory, §7 H5).
- **WRK-9.** `error_type` mislabeled: any non-captcha error becomes `"timeout"` (crawl.py:88), including "Playwright not installed" and proxy auth failures. Classify properly or store the truncated error string.

### Low

- New `redis.from_url` client per task invocation (crawl.py:63) — hoist to module level.
- `session_request_n`/`session_age_minutes` never populated in RequestLog — two always-zero ML features.
- `print()` in ml/trainer.py:13,20 — switch to `logging`.

---

## 5. ML Pipeline Findings (`ml/`)

**The model as-built will show great validation metrics and be useless live.** Two structural problems:

**ML-1 (Critical). Target leakage.**
ml/features.py:5-19 includes `http_status`, `captcha_signal`, `load_time_ms`, `response_size_bytes` as features; the label is `extraction_success`. At training time these are the *outcomes of the very request being labeled* (`captcha_signal=1` ⇒ failure, almost by definition). At inference, crawl.py:54-57 hardcodes them (`http_status: 200, captcha_signal: 0, load_time_ms: 0, response_size_bytes: 0`) — so the model sees "perfect request" every time and predicts low risk always.
**Fix:** drop all four post-response columns from `FEATURE_COLS` and the training SQL. Legitimate pre-request features: domain, proxy_type, geo, hour-of-day, prior block rates, session age/count.

**ML-2 (Critical). Train/serve skew on every derived feature.**
- `domain_hash`: training uses Postgres `hashtext(domain)` (features.py:43); serving uses Python `abs(hash(domain)) % 10**9` (crawl.py:44) — different functions, and Python's `hash()` is **randomized per process** (PYTHONHASHSEED), so it isn't even stable between two workers.
- `geo_country_code`: same mismatch.
- `prior_block_rate_7d`: training computes a per-`(domain, proxy_type)` running window (features.py:56-65); serving computes a whole-domain 7-day average (crawl.py:29-41). Different feature, same name.
**Fix:** one shared feature-builder used by both paths; deterministic hash (`int(hashlib.md5(s.encode()).hexdigest(), 16) % N`) on both sides; align the prior's definition.

**ML-3 (High). Model artifact is container-local and never reloaded.**
ml/model.py:11 writes `ml/artifacts/proxy_risk_model.joblib` to the container FS; no volume mounts it in either compose file; `predictor = Predictor()` (predictor.py:21) loads once at import and never reloads. The nightly 02:00 retrain writes a file that (a) other containers never see, (b) vanishes on `up --build`, and (c) even the training worker's already-forked children ignore. Net: **"ML-assisted routing" permanently runs on the rule-based fallback in realistic deploys.**
**Fix:** shared named volume `/app/ml/artifacts` on worker+beat+api in both compose files; `Predictor` re-checks file mtime per call (cheap `stat`) and reloads on change.

**ML-4 (Medium).** `train_test_split(stratify=y)` with the 100-row minimum and an imbalanced early dataset raises on a <2-member class; retrain task has no try/except → nightly retrain just fails. Add a class-count guard and `random_state`. (The `< 100 rows → skip` guard in trainer.py:11 works — it will not train on 0 rows.)
**ML-5 (Medium).** Window-function NULL on each partition's first row + `dropna` discards every cold-start domain's first sample. `COALESCE(..., 0.2)` to match the serving default.
**ML-6 (Low).** Label noise: "blocked" currently = any `NOT extraction_success`, including CSS-selector misses. Better label: `captcha_signal OR http_status IN (403, 429, 503)`.

**On Bedrock/self-supervised (team question):** see §0. Current approach is supervised XGBoost on self-labeling crawl logs — architecturally right for tabular data at this volume. Bedrock adds nothing here (it's an LLM/embedding service). Skip it; fix ML-1/ML-2/ML-3 and you'll have an honest, demo-able model. For the demo narrative, the **rule-based fallback + ML blend** is fine — just make sure the routing-decision panel shows real decisions (§6).

---

## 6. Dashboard & Frontend↔Backend Connectivity (`dashboard/`)

### 6.1 Wire-contract verdict

The SKU/Alerts/price-history spine is genuinely wired to the real API and paths/methods all match (full matrix audited — no path or pagination-envelope mismatches; `/api/v1` prefix consistent). The problems are data shape, configuration, and mock data.

### Critical

**F-1 (= SS-6). Decimal-as-string crashes the alerts pipeline.**
All money/percent fields are `Decimal` in api/schemas/{sku,alert,price}.py → Pydantic v2 serializes them as JSON **strings** (`"19.99"`); dashboard/src/lib/types.ts declares them `number`. dashboard/src/hooks/use-api.ts:90 calls `alert.competitor_price?.toFixed(2)` → **TypeError on every `price_drop` alert** (which always carries `competitor_price`). The throw is inside a React Query `select`, so the Alerts page shows "Failed to load alerts" and Overview shows "No active alerts". SkuDetail.tsx:143-148 already wraps values in `Number(...)` — evidence the team hit this once and patched one page.
**Fix (pick one):** coerce all numeric fields once in `request<T>`/per-fetch mappers; **or** change backend schemas to `float` for these fields; **or** add a Pydantic serializer (`json_encoders={Decimal: float}` equivalent / `Annotated[Decimal, PlainSerializer(float)]`).

**F-2 (= SS-5). No way to point the frontend at the cloud backend.**
api.ts:11 uses relative `/api/v1`; the only bridge is the Vite dev proxy hardcoded to `http://localhost:8000` (vite.config.ts:15-17). No `VITE_API_URL` anywhere; no `dashboard/.env.example`; a production build has no proxy at all.
**Fix:**
```ts
// api.ts
const BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;
// vite.config.ts
target: process.env.VITE_API_TARGET || "http://localhost:8000",
```
plus `dashboard/.env.example` with `VITE_API_URL=http://<ec2-host>:8000` (and `VITE_API_KEY` once SEC-1 lands). CORS already permits this (wildcard); after SEC-2 tightening, include `http://localhost:5173` in allowed origins. Mixed-content note: local `http://` frontend → `http://` EC2 is fine; an **https** CloudFront-hosted build calling plain-http EC2 will be hard-blocked — for demo-day hosting use the CloudFront `/api/*` origin trick (§7 H3).

### High

**F-3. Three dashboard pages present fake data as real — the single biggest judge-credibility risk.**
- **Jobs page: 100% mock** (`mockJobs`, hardcoded "Queue depth 128", "12/16 workers" — Jobs.tsx:10,22-25; zero API calls). After "Run crawl", judges see plausible fake rows that never change.
- **Proxy & ML page: mostly mock** — all 4 KPIs, proxy-mix chart, heatmap (it fetches real risk scores but only changes the *caption* to "Live data — N domains" while still rendering mock cells, Proxy.tsx:25,67-69,83); ML card has hardcoded "AUC 0.913"/SHAP numbers.
- **Scrapers page: silent mock fallback** — when the API returns `[]` or errors, a hardcoded table renders with no visual distinction (Scrapers.tsx:64,88-117). A fresh EC2 deploy with an empty `request_logs` table shows mock data labeled as real.
- Cosmetic falsehoods: hardcoded "production" badge (app-shell.tsx:57-60), "prod · us-east-1" footer while infra is ap-southeast-1 (app-sidebar.tsx:116).
**Fix:** wire Jobs to a real minimal jobs list (Redis-backed, OPS-1) + the existing `GET /jobs/{job_id}`; wire Proxy/Scrapers KPIs to real aggregates over `request_logs`/`ml_routing_decisions` (one small `/api/v1/stats` endpoint covers most of it); anywhere mock remains, add a visible "sample data" badge. Never let mock and real be visually indistinguishable.

**F-4. No polling/auto-refresh — the live-crawl demo moment doesn't work.**
After "Run crawl", nothing refetches: `refetchOnWindowFocus: false` (main.tsx:11), no `refetchInterval` on skus/alerts/price-history, `useTriggerCrawl` has no `onSuccess` invalidation and never polls `fetchJobStatus` (the one endpoint built for this — currently unused).
**Fix:** on trigger success, poll `GET /jobs/{id}` every 3–5 s until done, then invalidate skus/alerts/price-history queries; or simply add `refetchInterval: 5000` to those hooks. Pairs with OPS-1 (Redis job status) so completion is actually observable.

**F-5. Trigger-crawl failures are silent.**
If Redis/Celery is down, `POST /jobs/trigger` 500s; the UI just flips the button text back (Overview.tsx:44-50, SkuDetail.tsx:71-78). Sonner is installed but no `<Toaster>` is mounted.
**Fix:** mount `<Toaster/>` in main.tsx; toast on mutation error. Presenter must never click a button and get nothing.

### Medium

- **F-7.** `stockout_opportunity` alert type unmapped — frontend map only knows `"stockout"` (use-api.ts:58-64), so the stockout demo alert renders as "Price spike", severity info. One-line fix.
- **F-8.** Overview ignores query errors — API down renders "0 tracked SKUs / No active alerts", indistinguishable from healthy-but-empty. Surface error state (Skus/Alerts pages already do this right).
- **F-9.** Alerts "Dismissed" tab is permanently empty — backend `GET /alerts` only returns non-dismissed (alert_engine.py:64-71). Add `?include_dismissed=true` or drop the tab.
- **F-10.** Dead-on-arrival UI controls: "Add SKU" button has no onClick (Skus.tsx:32), no delete-SKU control, "Import CSV" decorative, Settings page saves nothing, global search/⌘K/Export non-functional. Either wire the SKU create/delete (hooks `useCreateSku`/`useDeleteSku` already exist, unused!) or remove the controls before judges click them. CSV upload is a proposal commitment — `POST /skus` accepting CSV is still unbuilt (plan gap §1.2 stands).
- **F-11.** Evidence tab shows 6 hardcoded placeholder boxes (SkuDetail.tsx:161-173) while a real `/screenshots/{event_id}` endpoint exists, orphaned. Wire it (needs `price_event_id` exposed in the summary, §2 Low). Evidence screenshots are a proposal headline.

### Low

- `AlertFeed.jsx`, `SKUTable.jsx` — dead code, zero imports; delete.
- Unused api surface: `fetchLatestPrices`, `fetchJobStatus`, `fetchProxyUsage`, `useHealth` (the health hook exists with 30s polling but is never mounted — mount it and drive the "production" badge with it, replacing the hardcoded one).
- `tsconfig.tsbuildinfo` committed; React 19 + recharts peer-dep warnings (use `npm install`, not `npm ci` strict); Google Fonts from CDN — broken fonts on locked-down demo wifi.

---

## 7. Infrastructure / Deployment Findings (`infra/`, Docker, CI)

### Critical

**INF-C1. The documented local quickstart cannot boot.**
`.env.example` has `POSTGRES_HOST=localhost` / `REDIS_URL=redis://localhost:6379/0`, and docker-compose.yml feeds it via `env_file` to api/worker/beat. Inside containers, `localhost` is the container itself → `alembic upgrade head` dies, workers can't reach Redis. Compose service names are `postgres`/`redis`.
**Fix:** add service-level `environment: { POSTGRES_HOST: postgres, REDIS_URL: redis://redis:6379/0 }` to api/worker/beat in docker-compose.yml (service env beats env_file); keep `.env.example` as-is for bare-python runs.

**INF-C2 (= SS-1).** Browsers not installed in the worker image — see SCR-1 for the fix. Worker image grows ~3 GB → see H4.

**INF-C3. EC2 containers cannot reach IMDS credentials — S3 uploads fail from Docker even with the IAM role.**
infra/modules/compute/main.tf:99-118 has no `metadata_options`; AL2023 enforces IMDSv2 with hop limit 1, and a bridge-network container needs 2 hops → boto3 `NoCredentialsError` at `put_object`, which (per SCR-14) currently fails the whole scrape.
**Fix:**
```hcl
metadata_options {
  http_tokens                 = "required"
  http_put_response_hop_limit = 2
}
```
plus the SCR-14 code fix so evidence-upload failure degrades gracefully.

**INF-C4. deploy.yml deploys nothing.**
.github/workflows/deploy.yml builds images on the runner and exits ("Wire ECR push + EC2/ECS deploy in follow-up"); user-data never clones the repo. Deployment is fully manual.
**Fix (~90 min, no ECR):** SSM-based deploy — `aws ssm send-command ... 'cd /opt/pricesync/app && git pull && docker compose -f docker-compose.prod.yml up -d --build'`. Requires attaching `AmazonSSMManagedInstanceCore` to the EC2 role (also fixes H7).

### High

**INF-H1. Production `.env` (written by user-data) is missing Torch creds, SECRET_KEY, S3 bucket — and `ENVIRONMENT=dev` means the insecure-defaults validator never fires.**
infra/modules/compute/user-data.sh.tpl:14-22 writes only `POSTGRES_*`, `REDIS_URL`, `ENVIRONMENT=${environment}`; terraform.tfvars.example has `env = "dev"`. Consequences: **the deployed product currently scrapes proxyless from the EC2 IP** (SCR-12) — the exact thing the competition entry exists to avoid; `SECRET_KEY` stays `changeme...`; bucket name works only by accidental default-match.
**Fix:** template `S3_EVIDENCE_BUCKET` into user-data; document the post-provision step to append Torch creds; set `ENVIRONMENT=production` on the demo box (or strengthen the validator).

**INF-H2. Port 8000 (and SSH by default) open to 0.0.0.0/0 with no auth.** main.tf:36-41; variables.tf `your_ip` defaults to `0.0.0.0/0`. Anyone can burn your Torch bandwidth via `/jobs/trigger`. **Fix:** restrict 8000 + 22 to team IPs (the frontend is local during testing — nothing public needs 8000); pair with SEC-1 API key for demo day.

**INF-H3. CloudFront-hosted dashboard can never reach the API.** Relative base + no `/api/*` behavior on the CDN + http-only EC2 → 404s from S3 origin and mixed-content blocks. **Fix:** for demo-day HTTPS, add a second CloudFront origin pointing at EC2 (`origin_protocol_policy = "http-only"`, port 8000) with an ordered behavior `path_pattern = "/api/*"`, POST/PATCH allowed, caching disabled — free TLS, no certs/Caddy/ALB. (For the local-frontend phase, F-2's `VITE_API_URL` fix is sufficient.)

**INF-H4. Root EBS volume unsized → default 8 GiB dies under 3 GB browser images + build cache.** No `root_block_device` in main.tf. **Fix:** `root_block_device { volume_size = 50, volume_type = "gp3" }` + a `docker system prune -af --filter "until=72h"` timer.

**INF-H5. OOM risk: t3.large (8 GB) + worker `--concurrency=4` + Chromium/Camoufox per child + 2 uvicorn workers, no swap, no mem limits.** docker-compose.prod.yml:14. **Fix (pick two):** `--concurrency=2`; 4 GB swapfile in user-data; `t3.xlarge` for the demo month (~$0.21/h); `mem_limit` on the worker.

**INF-H6. user-data installs standalone `docker-compose` v1 binary but all docs/commands use `docker compose` (plugin).** First-deploy papercut on AL2023 ("'compose' is not a docker command"). **Fix:** install as CLI plugin into `/usr/local/lib/docker/cli-plugins/`.

**INF-H7.** EC2 role lacks `AmazonSSMManagedInstanceCore` (needed for C4's deploy) and SSH CIDR defaults open. Attach the managed policy; make `your_ip` required.

### Medium

- **INF-M1. No `.dockerignore`** — `COPY . .` bakes `.git`, `dashboard/node_modules`, Terraform state, and **a local `.env` with real secrets** into image layers (pydantic-settings will even read a stale baked `/app/.env` as fallback). Add one: `.git`, `.env`, `dashboard/`, `infra/`, `*.tfstate*`, `tests/`, `.cursor/`, `__pycache__`, `ml/artifacts/*.joblib`.
- **INF-M2.** ML artifact volume — see ML-3.
- **INF-M3.** Prod compose: no healthchecks, no `depends_on` ordering; worker can race `alembic upgrade head` (only the api service runs it) → `UndefinedTable` noise on first boot. Add an api healthcheck (python urllib one-liner — the slim image has no curl) hitting the **deep** health endpoint (OPS-2), and `depends_on: api: condition: service_healthy` for worker/beat, or a one-shot `migrate` service.
- **INF-M4.** CI (`test.yml`) runs unit tests only — should pass as-is (lazy browser imports, mocked Redis, explicit asyncio markers) but integration tests never run. ~15 lines adds postgres+redis services, `alembic upgrade head`, and `pytest tests/unit tests/integration` — permanently catches the model/migration-drift class.
- **INF-M5.** Containers run as root — and Chromium under root needs `--no-sandbox`; once Playwright is installed this commonly breaks. `useradd app` + `USER app` (run `playwright install` as that user).
- **INF-M6.** ElastiCache: no AUTH/TLS (acceptable for MVP — SG-gated), but the single 555 MB t3.micro holds broker + results + RedBeat + sessions. Do now: `result_expires = 3600` + `task_ignore_result = True` (WRK-7). AUTH post-demo.

### Low

- alembic.ini:6 hardcodes a credentialed URL (harmless — env.py overrides — but remove it).
- Dev compose runs Postgres 16, RDS is pinned to 15 — align (use `postgres:15-alpine` locally).
- S3 bucket names (`pricesync-evidence-dev`) are globally unique — add an account-id/random suffix or `terraform apply` may fail.
- Migration 001 otherwise matches the models column-for-column (verified) — only the index/`server_default` gaps noted in CON-2 / §2 Low.

### 7.3 EC2 vs ECS — Decision

**Stay on EC2.** Full reasoning in §0. The minimal hardening list, in order (~1.5 days):
1. INF-C2 browsers in worker image + INF-C3 IMDS hop limit (without these the product doesn't work) — ½ day
2. INF-H4 50 GB gp3 + swap or t3.xlarge + `--concurrency=2` — 1 h
3. INF-H1 complete the prod `.env` (Torch creds, `ENVIRONMENT=production`, bucket) — 1 h
4. INF-H2 lock SG to team IPs now; INF-H3 CloudFront `/api/*` behavior for demo-day HTTPS — 2 h
5. INF-C4/H7 SSM deploy + compose-plugin fix (INF-H6) — 2–3 h
Explicitly **not** before the demo: ECS/Fargate, ALB, SQS, Redis AUTH/TLS, multi-AZ RDS.

---

## 8. Recommended 2-Week Execution Plan (feasibility-checked)

Three people, ~14 working days. Items reference findings above. The guiding rule: **the demo path (upload SKU → live crawl through Torch proxies → real price on dashboard → alert fires → evidence screenshot) must work flawlessly; everything else is negotiable.**

### Week A — make the machine actually work (days 1–6)

**Day 1–2 · Unblock scraping (one person on infra, one on scrapers):**
1. SCR-1/INF-C2: playwright + camoufox in requirements + Dockerfile.worker; startup import assert.
2. SCR-3 + SCR-4: fix Playwright proxy dict + **verify Torch Labs' real credential/geo/session format with a live request** (highest-priority unknown in the whole project — do this on day 1).
3. SCR-2: dispatcher escalates on any failure.
4. INF-C1: compose service-level env overrides. INF-C3: IMDS hop limit + SCR-14 (screenshot upload must not fail the scrape).
5. INF-H1: Torch creds + `ENVIRONMENT=production` on EC2. INF-H4/H5: disk + memory headroom.

**Day 2–3 · Stop fabricating data:**
6. SCR-5: mandatory currency symbol + targeted-node extraction.
7. SCR-6: shared captcha-signal module + Amazon signals. SCR-13: real camoufox http_status.
8. SCR-10: validate Amazon + Newegg extractors against live pages **through the proxies**; fix selectors; fix the Newegg AttributeError. Decision point: keep BestBuy/Mouser only if selectors prove out by day 5 — otherwise de-scope to 2 rock-solid competitor sites (proposal promised 2–3; two working beats four broken).

**Day 3–4 · Demo-path correctness (backend person):**
9. F-1: Decimal serialization fix (backend `float` fields is the cheapest single-point fix).
10. F-2: `VITE_API_URL` + dashboard/.env.example — unblocks the local-frontend/cloud-backend testing phase immediately.
11. OPS-1: Redis-backed job status with progress counters. F-4: poll job status after trigger + invalidate queries. F-5: mount Toaster + error toasts.
12. CORR-1: add `our_price` to SKU + real undercut alert. CORR-2: stockout dedup. F-7: alert-type mapping.
13. BUG-1/CON-1: cascade migration (one migration together with `our_price`).

**Day 5–6 · Security minimum + deploy loop:**
14. SEC-1: X-API-Key dependency + frontend header. SEC-2: CORS origin list. INF-H2: SG lockdown.
15. INF-C4/H6/H7: SSM deploy pipeline so the remaining week iterates fast.
16. WRK-1: request_log written on every failure path (the ML model's food supply). WRK-2: single-transaction crawl.
17. **End-of-week gate: full E2E rehearsal — local frontend → EC2 API → Celery → Torch residential proxy → real Amazon/Newegg page → price in Postgres → alert on dashboard → screenshot in S3.** Do not start Week B until this passes.

### Week B — make it impressive (days 7–12)

18. ML honesty pass: ML-1 (drop leaked features), ML-2 (shared feature builder + deterministic hash), ML-3 (artifact volume + mtime reload), ML-4 (stratify guard). Then run real crawls for 2–3 days to accumulate honest `request_logs` and retrain. (You need 100+ rows — schedule crawls early in the week.)
19. F-3: kill mock data — wire Jobs page to real job statuses; add a small `/api/v1/stats` endpoint (counts/success-rate/tier-mix over request_logs + ml_routing_decisions) feeding Proxy/Scrapers/Overview KPIs; "sample data" badge on anything still mocked.
20. F-11: wire the Evidence tab to `/screenshots/{event_id}` (expose `price_event_id` in summaries). Evidence screenshots are a proposal headline — judges will ask.
21. J3 (from the plan — still the best demo idea): a live routing panel showing "tier 1 → CAPTCHA → escalate tier 2 → success via residential-US" from `ml_routing_decisions` — this visualizes exactly what the sponsor wants to see.
22. F-10: wire Add-SKU (hook already exists) + CSV upload (proposal commitment); remove dead controls (Settings save, Export, ⌘K) rather than shipping decoration.
23. SCR-7 (abort spiral cap), SCR-9 (retire sessions on block), SCR-8 (real ISP routing) — in that order of demo value.
24. SCR-11: playwright-stealth + geo-aligned timezone/locale.
25. BUG-2/CON-2: latest-price query + index (dashboard snappiness with real data).
26. INF-M3/OPS-2: deep health check + compose healthchecks. INF-M4: integration tests in CI.

### Days 13–14 — freeze & rehearse
27. Code freeze except showstoppers. Seed a believable demo dataset (50–100 SKUs per the proposal). Two full pitch run-throughs against the live system + a recorded backup video of the E2E flow (insurance against demo-day wifi/proxy hiccups).
28. Non-code judging assets (from the plan §6.3 — still required): customer discovery artifact, proxy cost-vs-revenue numbers, the architecture/routing diagram.

### Explicitly de-scoped (do not spend time)
ECS migration, Bedrock/self-supervised ML, SHAP explanations (hardcoded card → remove or label honestly), Mouser extractor (unless trivially fixed), Redis AUTH/TLS, multi-AZ, comprehensive test coverage beyond CI-green, RBAC/JWT (API key is enough), WRK-5 async-Celery refactor, WRK-6 queue split (nice-to-have).

---

## 9. Cross-Cutting Issue Index (for the fixing AI)

Quick lookup of every file with known issues:

| File | Findings |
|---|---|
| api/main.py | SEC-1, SEC-2 |
| api/config.py | S3-partial (env-gated validator), BUG-3 (truthy bucket default), INF-H1 |
| api/routers/jobs.py | OPS-1, SEC-1 |
| api/routers/skus.py | BUG-2 (N+1), S8-partial, Low (no pagination/unique) |
| api/routers/prices.py | Low (duplicate endpoint) |
| api/routers/ml.py | BUG-4 |
| api/routers/screenshots.py | BUG-3, S12 |
| api/routers/health.py | OPS-2 |
| api/routers/proxy.py | Low (raw 500s) |
| api/services/alert_engine.py | CORR-1, CORR-2, SEC-3, WRK-2 (inner commit) |
| api/services/price_normalizer.py | CORR-3 |
| api/models/sku.py + migrations/001 | BUG-1, CON-1, CON-2, Low (uuid server_default) |
| api/schemas/{sku,alert,price}.py | F-1 (Decimal), Low (screenshot_url never set) |
| normalizer/price_parser.py | SCR-5 (SS-4), B8 |
| normalizer/{stock,shipping}_parser.py | SCR-16 |
| normalizer/confidence_scorer.py | Low |
| extractors/amazon.py, bestbuy.py, newegg.py, mouser.py | SCR-10 |
| extractors/registry.py | Low (normalization) |
| scrapers/dispatcher.py | SCR-2 (SS-2), SCR-8 (label overwrite), SCR-9 (no retire call) |
| scrapers/tier1/cffi_scraper.py | SCR-12, SCR-17, SCR-18 |
| scrapers/tier2/playwright_scraper.py | SCR-3 (SS-3), SCR-11, SCR-14, L4 (sync redis in async) |
| scrapers/tier3/camoufox_scraper.py | SCR-3, SCR-13, B9 |
| proxy/proxy_builder.py | SCR-4 (SS-3), S4 (creds in error strings), SCR-8 (build_isp_proxy unused) |
| proxy/router.py | SCR-7, Low (dead thresholds) |
| proxy/session_manager.py | SCR-15, SCR-9 |
| workers/tasks/crawl.py | WRK-1..5, ML-2 (serving features), C1, B5 |
| workers/tasks/alerts.py | WRK-4 (dead task) |
| workers/celeryconfig.py | WRK-6, WRK-7, WRK-8 |
| ml/features.py | ML-1, ML-2, ML-5 |
| ml/model.py | ML-3, ML-4 |
| ml/predictor.py | C3 (no reload), ML-3 |
| ml/trainer.py | C2 (print), engine leak |
| dashboard/src/lib/api.ts | F-2 (SS-5), SEC-1 header needed |
| dashboard/src/hooks/use-api.ts | F-1 crash point (:90), F-7 (:58-64), F-4 (no polling) |
| dashboard/src/pages/Jobs.tsx | F-3 (100% mock) |
| dashboard/src/pages/Proxy.tsx | F-3 (mock heatmap with "live" caption) |
| dashboard/src/pages/Scrapers.tsx | F-3 (silent mock fallback) |
| dashboard/src/pages/Overview.tsx | F-5, F-8 |
| dashboard/src/pages/SkuDetail.tsx | F-11 (fake evidence) |
| dashboard/src/pages/Skus.tsx | F-10 (dead buttons), hardcoded error copy |
| dashboard/vite.config.ts | F-2 |
| dashboard/src/components/{AlertFeed,SKUTable}.jsx | dead code |
| docker-compose.yml | INF-C1, ML-3 (no artifact volume) |
| docker-compose.prod.yml | INF-H5 (concurrency 4), INF-M3, OPS-1 (workers 2 vs in-mem dict) |
| Dockerfile.worker / Dockerfile.api | INF-C2 (SS-1), INF-M1, INF-M5 |
| .env.example | INF-C1 |
| infra/modules/compute/main.tf | INF-C3, INF-H2, INF-H4, INF-H7 |
| infra/modules/compute/user-data.sh.tpl | INF-H1, INF-H6, INF-C4 |
| .github/workflows/deploy.yml | INF-C4 |
| .github/workflows/test.yml | INF-M4 |
| tests/unit/test_ml_predictor.py | vacuous (reload-after-patch undoes the mock) |
| tests/unit/test_dispatcher.py, test_proxy_router.py | conditional assertions can silently skip |

**Test-suite note:** ~20 test files exist and the parser/extractor/session/schema tests are genuinely good. Gaps that matter: zero coverage of `workers/tasks/crawl.py` (the critical path), the dispatcher's *non-captcha* failure path (where SS-2 hides), ml trainer/features SQL, and the S3 screenshot path. `test_ml_predictor.py` passes while asserting nothing (it `reload()`s the module after patching, restoring the real class). Fix tests opportunistically as you fix the code paths above — don't block demo work on coverage.
