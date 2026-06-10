# PriceSync — Progress Log

Last updated: June 10, 2026

## Overview

PriceSync is a competitor price monitoring system built from `PriceSync_Engineering_Plan.md`. It crawls retailer product pages on a schedule, normalizes prices, stores history, fires alerts, and uses ML-assisted proxy routing to pick the cheapest successful scrape tier.

The repository started as planning documents only and was implemented as a greenfield MVP in this workspace.

---

## Phase 1 — Plan Review

Before implementation, the engineering plan was reviewed for gaps and deployment fit.

### Issues identified in the proposal

| Area | Finding |
|------|---------|
| Deployment | EC2 user-data cloning repo with `.env.example` is brittle; no CI/CD artifact pipeline |
| Security | No API auth; security groups expose 8000/80/443 to `0.0.0.0/0` |
| Architecture | Original MVP co-located Postgres + Redis on EC2 — data loss risk on instance failure |
| ML | Needs 100+ labeled `request_logs` rows before training; cold-start not addressed |
| Schema vs ML | `proxy_type` encoded as int in features but stored as TEXT in DB |
| Resource sizing | `t3.large` tight for Playwright + Camoufox + 4 Celery workers |
| Tier 2/3 | Playwright/Camoufox not in `requirements.txt`; large Docker images |
| Alert engine | Undercut logic undefined (no “our price” reference) |
| FX normalization | Static currency table — not production-grade |
| Job tracking | In-memory job status lost on API restart |

### Deployment decision: EC2 vs ECS

**MVP (now → demo):** EC2 + Docker Compose  
**Production (post-demo):** ECS Fargate + managed services

| Factor | EC2 + Compose | ECS Fargate |
|--------|---------------|-------------|
| Ops burden | Low — single host | Higher — task defs, services, ALB |
| Cost at demo scale | ~$60/mo `t3.large` + RDS/ElastiCache | Higher per-task + ALB overhead |
| Browser scrapers | Easier — shared RAM, persistent browsers | Harder — large images, per-task RAM |
| Scaling | Vertical only | Independent API/worker scaling |
| CI/CD | SSH/SSM + Compose pull | ECR + rolling deploys |

Scheduled 4-hour crawls with a small SKU set fit a single EC2 host through demo day. ECS remains the stated post-demo trajectory.

---

## Phase 2 — MVP Implementation

Full application scaffold built from the engineering plan.

### Backend API (`api/`)

- **FastAPI** application with routers:
  - Health, SKUs, prices, alerts, jobs, screenshots, ML insights, proxy usage
- **SQLAlchemy models** — SKUs, competitor URLs, price events, alerts, ML routing decisions, request logs
- **Alembic migration** — `migrations/versions/001_initial_schema.py`
- **Services** — price normalizer (static FX table), alert engine

### Workers (`workers/`)

- **Celery** with **RedBeat** scheduler
  - 4-hour crawl schedule
  - Nightly ML retrain task
- **`crawl_sku_competitor`** pipeline: proxy router → tier dispatcher → extract → persist → alert

### Scrapers (`scrapers/`)

| Tier | Technology | Status |
|------|------------|--------|
| 1 | `curl_cffi` | Fully implemented |
| 2 | Playwright | Optional import; graceful failure if not installed |
| 3 | Camoufox | Optional import; graceful failure if not installed |

Dispatcher uses ML routing with automatic tier fallback.

### Proxy & ML (`proxy/`, `ml/`)

- Torch Labs proxy URL builder, Redis session manager, adaptive router
- XGBoost trainer/predictor with **rule-based fallback** when no model artifact exists
- Torch API client stub

### Extractors & normalizer (`extractors/`, `normalizer/`)

- Domain registry: newegg, amazon, bestbuy, mouser, generic
- Price, stock, and shipping parsers
- Confidence scorer

### Frontend (`dashboard/`)

- Minimal React + Vite dashboard
- SKU table and alert feed
- Proxies `/api` to `:8000` in dev

### Tests

- **7 tests passing** — price parser, confidence scorer, proxy router, health endpoint
- Unit tests in `tests/unit/`, integration test in `tests/integration/`

### CI/CD (`.github/workflows/`)

- `test.yml` — runs pytest on push/PR
- `deploy.yml` — build workflow (ECR push / EC2 deploy not fully wired)

---

## Phase 3 — RDS & ElastiCache Migration

Postgres and Redis were removed from the production EC2 host and replaced with managed AWS services.

### What changed

| Component | Before | After |
|-----------|--------|-------|
| PostgreSQL | Container on EC2 (`docker-compose.prod.yml`) | **RDS PostgreSQL 15** in private subnets |
| Redis | Container on EC2 | **ElastiCache Redis 7.1** in private subnets |
| Prod compose | api + worker + beat + postgres + redis | api + worker + beat only |
| EC2 bootstrap | Generic setup | Writes `/opt/pricesync/.env` with RDS/ElastiCache connection strings |

### Terraform modules (`infra/`)

| Module | Purpose |
|--------|---------|
| `networking` | VPC, public subnet, **two private subnets** (multi-AZ for subnet groups) |
| `database` | RDS PostgreSQL — encrypted storage, automated backups, private SG |
| `cache` | ElastiCache Redis — single-node cluster, private SG |
| `compute` | EC2 instance, IAM role (S3 access), user-data template |
| `storage` | S3 buckets for evidence screenshots and frontend assets |
| `cdn` | CloudFront distribution for dashboard |

### Security group wiring

```
Internet → EC2 (pricesync-sg) → RDS :5432 (private)
                              → ElastiCache :6379 (private)
```

- EC2 ingress: 80, 443, 8000 (public), 22 (your IP only)
- RDS/ElastiCache: ingress from EC2 security group only — no public DB/Redis ports

### Key Terraform variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `postgres_password` | `null` (auto-generated) | RDS master password |
| `rds_instance_class` | `db.t3.micro` | RDS sizing |
| `rds_engine_version` | `15` | PostgreSQL version |
| `elasticache_node_type` | `cache.t3.micro` | Redis sizing |
| `elasticache_engine_version` | `7.1` | Redis version |

`terraform fmt` and `terraform validate` both pass.

### Production deploy flow

```bash
# 1. Provision infrastructure
cd infra
cp terraform.tfvars.example terraform.tfvars   # edit key_pair_name, your_ip
terraform init && terraform apply

# 2. Retrieve secrets
terraform output -raw postgres_password
terraform output redis_url

# 3. On EC2 — add remaining secrets to /opt/pricesync/.env
#    (SECRET_KEY, Torch Labs credentials, AWS keys)

# 4. Start app
ENV_FILE=/opt/pricesync/.env docker compose -f docker-compose.prod.yml up -d --build
```

### Git history

| Commit | Description |
|--------|-------------|
| `13ef427` | first commit — full MVP scaffold |
| `81f05f1` | added rds + elasticache (redis) |

---

## Phase 4 — Codebase Hardening & Grand Final Readiness

Audit, hardening, and test expansion phase to secure and verify the application before the Grand Final.

### Bug Fixes

- **B1: Pagination Dependency Injection**: Fixed pagination in [prices.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/api/routers/prices.py#L16) by properly using FastAPI's `Depends(pagination)`.
- **B10: Alert Engine Price Drop**: Replaced hardcoded placeholder in [alert_engine.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/api/services/alert_engine.py) with real price drop detection (≥5% drop compared to previous price event for the same competitor URL).
- **B9: Camoufox Status Code**: Added `http_status=200` to Camoufox scrapers' `ScrapeResult` in [camoufox_scraper.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/scrapers/tier3/camoufox_scraper.py#L78).
- **C5: Celery Retry Policy**: Added retry capability (`max_retries=3`, `default_retry_delay=30`) for SKU competitor crawl tasks in [crawl.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/workers/tasks/crawl.py#L159-L169).

### Security Hardening

- **S3: Production Environment Safety**: Added a Pydantic model validator in [config.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/api/config.py#L36-L48) to prevent running in production with default/insecure credentials.
- **S7: Collision-Resistant Screenshot Keys**: Swapped `hashlib.md5` for `hashlib.sha256[:32]` for evidence screenshot file keys in [playwright_scraper.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/scrapers/tier2/playwright_scraper.py#L29).
- **S8: SSRF Protection**: Added URL validation in [sku.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/api/schemas/sku.py#L14-L33) to block SSRF attempts (ftp/localhost/private subnets/loopback).
- **S9: SQL Injection Prevention**: Fixed SQL interpolation in [features.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/ml/features.py#L72) by using parameterized queries (`MAKE_INTERVAL(days => :lookback_days)`).
- **S13: Proper Exception Logging**: Configured explicit error logging with traceback context in the proxy router [router.py](file:///c:/Users/HP/Documents/VsCode/ProxyMaze_TBF/proxy/router.py#L1-L3) rather than silently swallowing exceptions.

### Test Suite (Expanded from 7 to 196 tests)

A massive test expansion covering all major components (unit and integration tests) to achieve high code confidence.
- **New/Expanded Tests**: Price, stock, and shipping parsers; confidence scoring; proxy builders & routers; Redis session managers; site-specific extractors (Newegg, Amazon, BestBuy, Mouser, Generic); ML feature encoding and predictors; CAPTCHA detection; Pydantic schemas; dispatcher routing; and API router endpoints.
- **Execution Results**: `196 passed, 12 skipped (requires DB), 0 failures` (verified locally).

---

## Current Architecture

```
┌─────────────────────────────────────────────────────────┐
│  EC2 (public subnet)                                    │
│  ┌─────────┐  ┌────────┐  ┌──────┐                      │
│  │   API   │  │ Worker │  │ Beat │   Docker Compose     │
│  └────┬────┘  └───┬────┘  └──┬───┘                      │
└───────┼───────────┼──────────┼──────────────────────────┘
        │           │          │
        ▼           ▼          ▼
┌──────────────┐  ┌──────────────────┐  ┌─────────────┐
│ RDS Postgres │  │ ElastiCache Redis │  │  S3 buckets │
│ (private)    │  │ (private)         │  │  + CloudFront│
└──────────────┘  └──────────────────┘  └─────────────┘
```

**Local dev** still uses containerized Postgres + Redis via `docker-compose.yml`.

---

## How to Run Locally

### Docker (recommended)

```bash
copy .env.example .env
docker compose up --build
# API docs: http://localhost:8000/docs
```

### Python only

```bash
pip install -r requirements.txt
alembic upgrade head
uvicorn api.main:app --reload --port 8000

# Separate terminals:
celery -A workers worker --loglevel=info
celery -A workers beat --scheduler redbeat.RedBeatScheduler
```

### Dashboard

```bash
cd dashboard
npm install && npm run dev
# http://localhost:5173
```

### Tests

```bash
python -m pytest tests/unit tests/integration -q
```

### Trigger a crawl

```bash
curl -X POST http://localhost:8000/api/v1/skus \
  -H "Content-Type: application/json" \
  -d '{"internal_sku":"RTX-4090","competitor_urls":[{"domain":"newegg.com","url":"https://www.newegg.com/..."}]}'

curl -X POST http://localhost:8000/api/v1/jobs/trigger \
  -H "Content-Type: application/json" \
  -d '{"all_active":true}'
```

---

## Remaining Work (Deferred)

- [ ] API authentication / RBAC (S1)
- [ ] CORS restriction for dashboard domain (S2)
- [ ] Rate limiting/throttling on API endpoints (S11)
- [ ] Unified worker DB session management (B5)
- [ ] N+1 query optimization in `list_skus` (B4)
- [ ] Full Playwright/Camoufox browser dependencies in Docker setup
- [ ] Dashboard: price charts, evidence viewer, ML insight panel, SKU manager UI
- [ ] Real undercut detection (needs "our price" data source)
- [ ] Live FX rates API integration (replacing static tables)
- [ ] AWS ECS Fargate deploy modules, ALB, SQS swap
- [ ] CI/CD pipeline completion (ECR push / EC2 SSM deploy in `deploy.yml`)
- [ ] SHAP feature importance explanations in ML insights
- [ ] Integration tests with real PostgreSQL/Redis instances
- [ ] Per-domain extractor tuning against live web page structures
- [ ] ElastiCache Redis AUTH configuration
- [ ] CSV SKU bulk upload endpoint
- [ ] Persistent Celery task/job tracking (migrated from in-memory dictionary)

---

## Blockers for Live Crawls

| Blocker | Notes |
|---------|-------|
| Torch credentials | `TORCH_USERNAME`, `TORCH_PASSWORD`, `TORCH_API_KEY` required |
| Playwright/Camoufox | Not in `requirements.txt`; need `playwright install` for tier 2/3 |
| AWS account | Terraform deploy needs credentials, key pair, bucket names |
| ML training data | Model trains only after 100+ `request_logs` rows |
