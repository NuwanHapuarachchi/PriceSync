# PriceSync — Complete Engineering Plan

> Team TheByteForce · Track 1 — The API Gap · Grand Final: July 12, 2026

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Tech Stack](#2-tech-stack)
3. [Folder Structure](#3-folder-structure)
4. [Infrastructure (IaC — Terraform)](#4-infrastructure-iac--terraform)
5. [ML Optimizer — Adaptive Proxy Cost Optimizer](#5-ml-optimizer--adaptive-proxy-cost-optimizer)
6. [Torch Labs Proxy Integration](#6-torch-labs-proxy-integration)
7. [Three-Tier Scraper System](#7-three-tier-scraper-system)
8. [Database Schema](#8-database-schema)
9. [API Design](#9-api-design)
10. [Celery Task Pipeline](#10-celery-task-pipeline)
11. [Confidence Scoring](#11-confidence-scoring)
12. [Development Timeline](#12-development-timeline)

---

## 1. Architecture Overview

```
┌───────────────────────────────────────────────────────────────────┐
│  Pricing Manager (browser)                                         │
│       │                                                            │
│       ▼                                                            │
│  CloudFront ──► S3 Static (React SPA)                             │
│       │                                                            │
│       ▼                                                            │
│  ALB ──► ECS / EC2  ──► FastAPI  ──► PostgreSQL (RDS)            │
│                │              │                                    │
│                │         Redis (ElastiCache)                       │
│                │              │                                    │
│                ▼              ▼                                    │
│          Celery Beat ──► SQS / Redis Broker                       │
│                │                                                   │
│                ▼                                                   │
│         Worker Pool ──► Proxy Router ──► Torch Labs Proxy         │
│                │              │          ├── Residential (rotating)│
│          Tier Dispatcher      │          ├── ISP Sticky            │
│         ├── Tier 1 curl_cffi  │          └── Plan X Hybrid        │
│         ├── Tier 2 Playwright │                                    │
│         └── Tier 3 Camoufox  │                                    │
│                │              │                                    │
│         Normalizer ◄──────────┘                                   │
│                │                                                   │
│         ├── Price Parser                                           │
│         ├── Stock Parser                                           │
│         ├── Shipping Parser                                        │
│         └── Confidence Scorer                                      │
│                │                                                   │
│         S3 Evidence (screenshots)                                  │
│                │                                                   │
│         Alert Engine ──► Dashboard ──► Pricing Manager            │
│                │                                                   │
│         ML Optimizer ◄── Request Log Table (PostgreSQL)           │
│         (XGBoost)  ──► Proxy Router decision                      │
└───────────────────────────────────────────────────────────────────┘
```

### Key design decisions

- **MVP deployment**: Single EC2 `t3.large` running Docker Compose. All services in one machine, minimal ops overhead for demo day.
- **Production path**: ECS Fargate per service, RDS PostgreSQL, ElastiCache Redis, SQS queue. Same Docker images, different orchestration.
- **Queue**: Celery + Redis for MVP (zero extra infra). SQS swap-out after launch.
- **Scrapers**: Three tools, dispatched by ML-predicted block risk, not hardcoded per domain.
- **Proxy**: Torch Labs provides the IP pool. PriceSync provides the intelligence layer (which type, when, for how long).

---

## 2. Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | React 18 + Vite + TailwindCSS + Recharts | Fast dev, Recharts for price-history charts |
| API | FastAPI + Pydantic v2 + SQLAlchemy 2.0 | Async native, auto OpenAPI docs |
| Task Queue | Celery 5 + Redis broker + Celery Beat | Scheduling, concurrency, retries |
| Tier 1 Scraper | `curl_cffi` (async) | TLS fingerprint bypass, 10–50× faster, no browser |
| Tier 2 Scraper | Playwright (Python) + `playwright-stealth` | JS-heavy SPAs, DataDome |
| Tier 3 Scraper | Camoufox | Cloudflare / Akamai hardened targets |
| DOM Parsing | `selectolax` (Modest) | 10× faster than BeautifulSoup |
| ML Model | XGBoost + scikit-learn + SHAP | Block-risk classifier, fast retraining |
| Feature Store | PostgreSQL `request_logs` table | Single source of truth for all ML features |
| Model Serving | `joblib` file + in-process predict | No separate inference server needed for MVP |
| Proxy | Torch Labs (residential + ISP + Plan X) | Primary proxy infrastructure |
| Primary DB | PostgreSQL 16 | Price history, SKUs, request logs, alerts |
| Cache | Redis 7 | Latest prices, session state, Celery broker |
| Object Store | AWS S3 | Evidence screenshots |
| CDN | AWS CloudFront | Frontend static assets |
| IaC | Terraform 1.8 | EC2/ECS, RDS, ElastiCache, S3, IAM |
| Containerisation | Docker + Docker Compose | Local dev and MVP deployment |
| CI/CD | GitHub Actions | Build → test → push to ECR → deploy |

---

## 3. Folder Structure

```
pricesync/
│
├── api/                              # FastAPI backend
│   ├── __init__.py
│   ├── main.py                       # App entry point, router registration
│   ├── config.py                     # Settings (pydantic-settings), reads .env
│   ├── dependencies.py               # DB session, auth, pagination deps
│   │
│   ├── routers/
│   │   ├── skus.py                   # POST /skus, GET /skus, DELETE /skus/{id}
│   │   ├── jobs.py                   # POST /jobs/trigger, GET /jobs/{id}
│   │   ├── prices.py                 # GET /prices/{sku_id}/history
│   │   ├── alerts.py                 # GET /alerts, PATCH /alerts/{id}/dismiss
│   │   ├── screenshots.py            # GET /screenshots/{price_event_id}
│   │   └── health.py                 # GET /health
│   │
│   ├── models/                       # SQLAlchemy ORM models
│   │   ├── sku.py
│   │   ├── competitor_url.py
│   │   ├── price_event.py
│   │   ├── request_log.py            # Every proxy request → ML training data
│   │   ├── alert.py
│   │   └── ml_routing_decision.py    # What the model recommended + outcome
│   │
│   ├── schemas/                      # Pydantic request/response schemas
│   │   ├── sku.py
│   │   ├── price.py
│   │   └── alert.py
│   │
│   └── services/
│       ├── alert_engine.py           # Undercut + stockout opportunity detection
│       └── price_normalizer.py       # Currency, format, geo normalization
│
├── workers/                          # Celery worker process
│   ├── __init__.py
│   ├── celeryconfig.py               # Broker URL, result backend, beat schedule
│   │
│   └── tasks/
│       ├── crawl.py                  # crawl_sku_competitor(sku_id, competitor_url_id)
│       ├── screenshot.py             # capture_evidence(url, proxy_config) → S3 key
│       ├── alerts.py                 # evaluate_alerts(price_event_id)
│       └── ml_retrain.py             # retrain_proxy_model() — runs nightly
│
├── scrapers/                         # Tiered scraper system
│   ├── __init__.py
│   ├── dispatcher.py                 # Chooses tier based on ML risk score
│   ├── base.py                       # ScrapeResult dataclass
│   │
│   ├── tier1/
│   │   ├── __init__.py
│   │   └── cffi_scraper.py           # curl_cffi async scraper, TLS fingerprint
│   │
│   ├── tier2/
│   │   ├── __init__.py
│   │   └── playwright_scraper.py     # Playwright + stealth patches
│   │
│   └── tier3/
│       ├── __init__.py
│       └── camoufox_scraper.py       # Camoufox Firefox-based scraper
│
├── proxy/                            # Torch Labs proxy management layer
│   ├── __init__.py
│   ├── torch_client.py               # Torch API: sub-users, usage, allocation
│   ├── proxy_builder.py              # Builds proxy URL strings with geo/session
│   ├── session_manager.py            # Sticky session lifecycle (create/extend/retire)
│   └── router.py                     # Adaptive router: picks proxy type per request
│
├── ml/                               # Adaptive Proxy Cost Optimizer
│   ├── __init__.py
│   ├── features.py                   # Feature engineering from request_logs
│   ├── model.py                      # XGBoost model class (train + predict)
│   ├── trainer.py                    # Training pipeline, saves model artifact
│   ├── predictor.py                  # Loads saved model, serves predictions
│   └── artifacts/
│       └── proxy_risk_model.joblib   # Saved model (gitignored, rebuilt on deploy)
│
├── normalizer/                       # Price/stock/shipping normalization
│   ├── __init__.py
│   ├── price_parser.py               # Extracts price from DOM, normalizes currency
│   ├── stock_parser.py               # In stock / low stock / out of stock
│   ├── shipping_parser.py            # Cart-level shipping cost extraction
│   └── confidence_scorer.py          # 0–1 confidence score per extraction
│
├── extractors/                       # Per-domain DOM extraction rules
│   ├── __init__.py
│   ├── registry.py                   # Maps domain → extractor class
│   ├── amazon.py
│   ├── newegg.py
│   ├── mouser.py
│   ├── bestbuy.py
│   └── generic.py                    # Fallback: heuristic price/stock detection
│
├── dashboard/                        # React 18 frontend
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── AlertFeed.jsx         # Real-time undercut / stockout alerts
│   │   │   ├── PriceChart.jsx        # Recharts price-history line chart
│   │   │   ├── SKUTable.jsx          # SKU list with competitor columns
│   │   │   ├── MLInsightPanel.jsx    # Block risk score, routing decisions
│   │   │   └── EvidenceViewer.jsx    # Screenshot preview from S3
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── SKUManager.jsx
│   │   │   └── Settings.jsx
│   │   ├── api/client.js             # Axios instance pointing to FastAPI
│   │   └── App.jsx
│   ├── package.json
│   └── vite.config.js
│
├── infra/                            # Terraform IaC
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── terraform.tfvars.example
│   └── modules/
│       ├── compute/                  # EC2 (MVP) or ECS (prod)
│       ├── database/                 # RDS PostgreSQL
│       ├── cache/                    # ElastiCache Redis
│       ├── storage/                  # S3 buckets (screenshots, frontend)
│       ├── cdn/                      # CloudFront distribution
│       └── networking/               # VPC, subnets, security groups
│
├── migrations/                       # Alembic DB migrations
│   ├── env.py
│   └── versions/
│
├── tests/
│   ├── unit/
│   │   ├── test_price_parser.py
│   │   ├── test_confidence_scorer.py
│   │   └── test_proxy_router.py
│   ├── integration/
│   │   ├── test_crawl_task.py
│   │   └── test_api_endpoints.py
│   └── conftest.py
│
├── .github/
│   └── workflows/
│       ├── test.yml                  # Run pytest on every PR
│       └── deploy.yml                # Build → ECR → EC2 deploy on main push
│
├── docker-compose.yml                # Full local dev: api, worker, postgres, redis
├── docker-compose.prod.yml           # EC2 MVP deployment
├── Dockerfile.api
├── Dockerfile.worker
├── .env.example
├── alembic.ini
└── requirements.txt
```

---

## 4. Infrastructure (IaC — Terraform)

### MVP: Single EC2 via Docker Compose

```hcl
# infra/modules/compute/main.tf  (MVP mode)

resource "aws_instance" "pricesync_mvp" {
  ami                    = "ami-0c02fb55956c7d316"  # Amazon Linux 2023
  instance_type          = "t3.large"               # 2 vCPU, 8GB RAM
  key_name               = var.key_pair_name
  vpc_security_group_ids = [aws_security_group.pricesync.id]
  subnet_id              = var.public_subnet_id
  iam_instance_profile   = aws_iam_instance_profile.pricesync.name

  user_data = <<-EOF
    #!/bin/bash
    yum update -y
    yum install -y docker git
    systemctl start docker
    systemctl enable docker
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" \
      -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
    cd /home/ec2-user
    git clone https://github.com/thebyteforce/pricesync.git
    cd pricesync
    cp .env.example .env
    docker-compose -f docker-compose.prod.yml up -d
  EOF

  tags = { Name = "pricesync-mvp" }
}

resource "aws_security_group" "pricesync" {
  name   = "pricesync-sg"
  vpc_id = var.vpc_id

  ingress { from_port = 80   to_port = 80   protocol = "tcp" cidr_blocks = ["0.0.0.0/0"] }
  ingress { from_port = 443  to_port = 443  protocol = "tcp" cidr_blocks = ["0.0.0.0/0"] }
  ingress { from_port = 8000 to_port = 8000 protocol = "tcp" cidr_blocks = ["0.0.0.0/0"] }
  ingress { from_port = 22   to_port = 22   protocol = "tcp" cidr_blocks = [var.your_ip] }
  egress  { from_port = 0    to_port = 0    protocol = "-1"  cidr_blocks = ["0.0.0.0/0"] }
}
```

### S3 + CloudFront for frontend

```hcl
# infra/modules/storage/main.tf

resource "aws_s3_bucket" "frontend" {
  bucket = "pricesync-dashboard-${var.env}"
}

resource "aws_s3_bucket_website_configuration" "frontend" {
  bucket = aws_s3_bucket.frontend.id
  index_document { suffix = "index.html" }
  error_document  { key    = "index.html" }
}

resource "aws_cloudfront_distribution" "dashboard" {
  origin {
    domain_name = aws_s3_bucket_website_configuration.frontend.website_endpoint
    origin_id   = "S3-pricesync-frontend"

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  enabled             = true
  default_root_object = "index.html"
  price_class         = "PriceClass_All"

  default_cache_behavior {
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    target_origin_id       = "S3-pricesync-frontend"
    viewer_protocol_policy = "redirect-to-https"
    forwarded_values {
      query_string = false
      cookies { forward = "none" }
    }
  }
}
```

### S3 for screenshots

```hcl
resource "aws_s3_bucket" "evidence" {
  bucket = "pricesync-evidence-${var.env}"
}

resource "aws_s3_bucket_lifecycle_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id
  rule {
    id     = "expire-old-evidence"
    status = "Enabled"
    filter { prefix = "screenshots/" }
    expiration { days = 90 }
  }
}
```

### IAM — EC2 instance can write to S3

```hcl
resource "aws_iam_role" "pricesync_ec2" {
  name = "pricesync-ec2-role"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow" Principal = { Service = "ec2.amazonaws.com" }
                   Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "s3_access" {
  name   = "pricesync-s3-policy"
  role   = aws_iam_role.pricesync_ec2.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"]
      Resource = ["${aws_s3_bucket.evidence.arn}/*",
                  "${aws_s3_bucket.frontend.arn}/*"]
    }]
  })
}
```

### docker-compose.prod.yml

```yaml
version: "3.9"

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB:       pricesync
      POSTGRES_USER:     ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 10s timeout: 5s retries: 5

  redis:
    image: redis:7-alpine
    volumes:
      - redisdata:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    build:
      context: .
      dockerfile: Dockerfile.api
    env_file: .env
    ports:
      - "8000:8000"
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_healthy }
    command: uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 2

  worker:
    build:
      context: .
      dockerfile: Dockerfile.worker
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_healthy }
    command: celery -A workers worker --loglevel=info --concurrency=4

  beat:
    build:
      context: .
      dockerfile: Dockerfile.worker
    env_file: .env
    depends_on:
      - redis
    command: celery -A workers beat --loglevel=info --scheduler redbeat.RedBeatScheduler

volumes:
  pgdata:
  redisdata:
```

---

## 5. ML Optimizer — Adaptive Proxy Cost Optimizer

### Concept

Every crawl request writes a row to `request_logs`. The ML model trains nightly on this table, learning which proxy configuration succeeds on which domain under which conditions. The predictor runs in-process (loaded once on worker startup) and adds ~1ms per routing decision.

### Feature Engineering (`ml/features.py`)

```python
import pandas as pd
from sqlalchemy import text

FEATURE_COLS = [
    "domain_hash",          # int-encoded domain
    "page_type",            # 0=product 1=cart 2=search 3=category
    "proxy_type",           # 0=residential_rotating 1=isp_sticky 2=plan_x
    "geo_country_code",     # int-encoded ISO country
    "session_request_n",    # how many requests in this session so far
    "session_age_minutes",  # age of the sticky session in minutes
    "hour_of_day",          # 0–23 (anti-bot intensity varies by time)
    "prior_block_rate_7d",  # rolling 7-day block rate for this domain+proxy_type
    "prior_captcha_rate_7d",
    "load_time_ms",         # page load time in ms (slow = suspicious)
    "response_size_bytes",  # very small = probably a block page
    "http_status",          # 200, 403, 429, 503 etc.
    "captcha_signal",       # 0 or 1 — CAPTCHA detected in response
]

TARGET_COL = "extraction_success"  # 1 = price+stock extracted, 0 = failed

def load_training_data(engine, lookback_days: int = 30) -> pd.DataFrame:
    query = text(f"""
        SELECT
            hashtext(domain)::bigint              AS domain_hash,
            page_type,
            proxy_type,
            geo_country_code,
            session_request_n,
            session_age_minutes,
            EXTRACT(HOUR FROM created_at)::int    AS hour_of_day,
            AVG(CASE WHEN NOT extraction_success THEN 1.0 ELSE 0.0 END)
                OVER (PARTITION BY domain, proxy_type
                      ORDER BY created_at
                      ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING)
                                                  AS prior_block_rate_7d,
            AVG(CASE WHEN captcha_signal THEN 1.0 ELSE 0.0 END)
                OVER (PARTITION BY domain, proxy_type
                      ORDER BY created_at
                      ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING)
                                                  AS prior_captcha_rate_7d,
            load_time_ms,
            response_size_bytes,
            http_status,
            captcha_signal::int,
            extraction_success::int
        FROM request_logs
        WHERE created_at > NOW() - INTERVAL '{lookback_days} days'
        ORDER BY created_at
    """)
    return pd.read_sql(query, engine)
```

### Model (`ml/model.py`)

```python
import xgboost as xgb
import joblib
import numpy as np
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score

MODEL_PATH = Path(__file__).parent / "artifacts" / "proxy_risk_model.joblib"

class ProxyRiskModel:
    def __init__(self):
        self.model: xgb.XGBClassifier | None = None

    def train(self, X: np.ndarray, y: np.ndarray) -> dict:
        X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.2, stratify=y)
        self.model = xgb.XGBClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            use_label_encoder=False,
            eval_metric="auc",
            early_stopping_rounds=20,
        )
        self.model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], verbose=False)
        preds = self.model.predict_proba(X_val)[:, 1]
        auc = roc_auc_score(y_val, preds)
        joblib.dump(self.model, MODEL_PATH)
        return {"val_auc": round(auc, 4), "n_train": len(X_tr)}

    def load(self):
        self.model = joblib.load(MODEL_PATH)
        return self

    def predict_block_risk(self, features: dict) -> float:
        """Returns probability that extraction FAILS (block risk 0–1)."""
        X = np.array([[features[col] for col in FEATURE_COLS]])
        success_prob = self.model.predict_proba(X)[0][1]
        return round(1.0 - success_prob, 4)
```

### Trainer (`ml/trainer.py`)

```python
from ml.features import load_training_data, FEATURE_COLS, TARGET_COL
from ml.model import ProxyRiskModel
from api.config import settings
from sqlalchemy import create_engine

def run_nightly_retrain():
    engine = create_engine(settings.database_url)
    df = load_training_data(engine, lookback_days=30)

    df = df.dropna(subset=FEATURE_COLS + [TARGET_COL])
    X = df[FEATURE_COLS].values
    y = df[TARGET_COL].values

    if len(X) < 100:
        print("[ML] Not enough data yet — skipping retrain")
        return

    model = ProxyRiskModel()
    metrics = model.train(X, y)
    print(f"[ML] Retrain complete: {metrics}")
    return metrics
```

### How routing uses it (`proxy/router.py`)

```python
from ml.predictor import predictor           # singleton loaded at worker startup
from proxy.proxy_builder import build_proxy_url
from proxy.session_manager import SessionManager

RISK_THRESHOLDS = {
    "proceed":          0.25,   # risk < 0.25 → use current config
    "rotate":           0.50,   # risk 0.25–0.50 → rotate residential IP
    "switch_isp":       0.70,   # risk 0.50–0.70 → switch to ISP sticky
    "slow_down":        0.85,   # risk 0.70–0.85 → slow + ISP sticky
    "abort":            1.01,   # risk > 0.85 → abort this attempt
}

def get_routing_decision(features: dict) -> dict:
    risk = predictor.predict_block_risk(features)

    if risk < RISK_THRESHOLDS["proceed"]:
        action = "proceed"
        proxy_type = features["proxy_type"]          # keep current
    elif risk < RISK_THRESHOLDS["rotate"]:
        action = "rotate"
        proxy_type = "residential_rotating"
    elif risk < RISK_THRESHOLDS["switch_isp"]:
        action = "switch_isp"
        proxy_type = "isp_sticky"
    elif risk < RISK_THRESHOLDS["slow_down"]:
        action = "slow_down"
        proxy_type = "isp_sticky"
    else:
        action = "abort"
        proxy_type = None

    return {
        "action": action,
        "proxy_type": proxy_type,
        "block_risk": risk,
    }
```

### Celery beat schedule for nightly retrain

```python
# workers/celeryconfig.py
from celery.schedules import crontab

beat_schedule = {
    "nightly-ml-retrain": {
        "task":     "workers.tasks.ml_retrain.retrain_proxy_model",
        "schedule": crontab(hour=2, minute=0),   # 2 AM nightly
    },
    "sku-price-check-every-4h": {
        "task":     "workers.tasks.crawl.enqueue_all_due_checks",
        "schedule": crontab(minute=0, hour="*/4"),
    },
}
```

---

## 6. Torch Labs Proxy Integration

### How Torch proxies work

Torch Labs provides HTTP/HTTPS/SOCKS5 proxies authenticated by username+password embedded in the proxy URL. Geo-targeting and session control are encoded in the credential string.

**Proxy URL format:**
```
# Rotating residential (new IP every request):
http://USERNAME:PASSWORD@HOST:PORT

# Sticky session with geo-targeting:
http://USERNAME:PASSWORD:country-US:session-abc12345@HOST:PORT
#                        └─ ISO code  └─ exactly 8 lowercase alphanumeric chars
#                           (uppercase)   sessions persist up to 168 hours (Plan X)

# ISP static:
http://USERNAME:PASSWORD@ISP_HOST:ISP_PORT
```

> Session ID must be **exactly 8 lowercase alphanumeric characters**. Generate fresh IDs with `secrets.token_hex(4)` (gives 8 hex chars).

### `proxy/proxy_builder.py`

```python
import secrets
from urllib.parse import quote

TORCH_HOST_RESIDENTIAL = "resi.torchlabs.xyz"    # replace with actual host from dashboard
TORCH_PORT_RESIDENTIAL = 8888

TORCH_HOST_ISP         = "isp.torchlabs.xyz"     # replace with actual host from dashboard
TORCH_PORT_ISP         = 9999

def _new_session_id() -> str:
    return secrets.token_hex(4)   # 8 lowercase hex chars, e.g. "a3f91b2c"

def build_rotating_proxy(username: str, password: str,
                          country: str | None = None) -> str:
    """Residential rotating — new IP every request."""
    safe_pw = quote(password, safe="")
    if country:
        cred = f"{username}:{safe_pw}:country-{country.upper()}"
    else:
        cred = f"{username}:{safe_pw}"
    return f"http://{cred}@{TORCH_HOST_RESIDENTIAL}:{TORCH_PORT_RESIDENTIAL}"

def build_sticky_proxy(username: str, password: str,
                        country: str | None = None,
                        session_id: str | None = None) -> tuple[str, str]:
    """
    Residential sticky session — same IP until session expires.
    Returns (proxy_url, session_id) so caller can reuse session_id.
    """
    sid = session_id or _new_session_id()
    safe_pw = quote(password, safe="")
    parts = [f"{username}:{safe_pw}"]
    if country:
        parts.append(f"country-{country.upper()}")
    parts.append(f"session-{sid}")
    cred = ":".join(parts)
    return f"http://{cred}@{TORCH_HOST_RESIDENTIAL}:{TORCH_PORT_RESIDENTIAL}", sid

def build_isp_proxy(username: str, password: str) -> str:
    """ISP static — dedicated IP for sustained sessions."""
    safe_pw = quote(password, safe="")
    return f"http://{username}:{safe_pw}@{TORCH_HOST_ISP}:{TORCH_PORT_ISP}"
```

### `proxy/session_manager.py`

```python
import time
import redis
import json

class SessionManager:
    """Tracks sticky session IDs and ages in Redis."""

    SESSION_MAX_REQUESTS = 50   # rotate after 50 requests even if not expired
    SESSION_MAX_AGE_MIN  = 60   # rotate after 60 minutes

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

    def _key(self, domain: str, geo: str) -> str:
        return f"proxy_session:{domain}:{geo}"

    def get_or_create(self, domain: str, geo: str,
                       username: str, password: str) -> dict:
        key = self._key(domain, geo)
        existing = self.redis.get(key)
        if existing:
            session = json.loads(existing)
            if (session["request_count"] < self.SESSION_MAX_REQUESTS and
                    time.time() - session["created_at"] < self.SESSION_MAX_AGE_MIN * 60):
                return session

        # Create new session
        session_id = secrets.token_hex(4)
        session = {
            "session_id":    session_id,
            "created_at":    time.time(),
            "request_count": 0,
            "domain":        domain,
            "geo":           geo,
        }
        self.redis.setex(key, self.SESSION_MAX_AGE_MIN * 60, json.dumps(session))
        return session

    def increment(self, domain: str, geo: str):
        key = self._key(domain, geo)
        data = self.redis.get(key)
        if data:
            session = json.loads(data)
            session["request_count"] += 1
            ttl = self.redis.ttl(key)
            self.redis.setex(key, max(ttl, 1), json.dumps(session))

    def retire(self, domain: str, geo: str):
        self.redis.delete(self._key(domain, geo))
```

### Torch API client (`proxy/torch_client.py`)

```python
import httpx
from api.config import settings

class TorchClient:
    """
    Wraps Torch Labs Reseller/Management API.
    Used for usage tracking and sub-user allocation.
    """
    BASE_URL = "https://api.torchlabs.xyz/v1"  # confirm with Torch docs

    def __init__(self):
        self.headers = {"Authorization": f"Bearer {settings.torch_api_key}"}

    async def get_usage(self) -> dict:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{self.BASE_URL}/usage", headers=self.headers)
            r.raise_for_status()
            return r.json()

    async def get_remaining_gb(self) -> float:
        usage = await self.get_usage()
        return usage.get("remaining_gb", 0.0)
```

---

## 7. Three-Tier Scraper System

### Base contract (`scrapers/base.py`)

```python
from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class ScrapeResult:
    url:               str
    success:           bool
    price:             float | None       = None
    currency:          str  | None        = None
    stock_status:      str  | None        = None   # "in_stock" | "low_stock" | "out_of_stock"
    shipping_cost:     float| None        = None
    raw_html:          str  | None        = None
    screenshot_path:   str  | None        = None   # S3 key
    confidence:        float              = 0.0    # 0.0 – 1.0
    http_status:       int  | None        = None
    load_time_ms:      int  | None        = None
    captcha_detected:  bool               = False
    proxy_type:        str  | None        = None
    session_id:        str  | None        = None
    tier_used:         int  | None        = None   # 1, 2, or 3
    error:             str  | None        = None
    scraped_at:        datetime           = field(default_factory=datetime.utcnow)
```

### Tier 1 — curl_cffi (`scrapers/tier1/cffi_scraper.py`)

```python
"""
Tier 1: Fast, no browser. curl_cffi mimics browser TLS fingerprint.
Use for: sites without heavy JS rendering (Newegg product JSON, REST endpoints,
         simple price pages where the number is in the initial HTML).
Proxy: Torch residential rotating.
"""
import asyncio
from curl_cffi.requests import AsyncSession
from scrapers.base import ScrapeResult
from proxy.proxy_builder import build_rotating_proxy
from api.config import settings
import time

IMPERSONATE = "chrome124"   # TLS/JA3 fingerprint to mimic

async def scrape(url: str, geo: str | None = None) -> ScrapeResult:
    proxy_url = build_rotating_proxy(
        settings.torch_username, settings.torch_password, country=geo
    )
    start = time.time()
    try:
        async with AsyncSession(impersonate=IMPERSONATE) as session:
            r = await session.get(
                url,
                proxy=proxy_url,
                timeout=20,
                headers={
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                },
            )
        load_ms = int((time.time() - start) * 1000)
        captcha = _detect_captcha(r.text)
        return ScrapeResult(
            url=url,
            success=r.status_code == 200 and not captcha,
            raw_html=r.text if r.status_code == 200 else None,
            http_status=r.status_code,
            load_time_ms=load_ms,
            captcha_detected=captcha,
            proxy_type="residential_rotating",
            tier_used=1,
        )
    except Exception as e:
        return ScrapeResult(url=url, success=False, error=str(e), tier_used=1)

def _detect_captcha(html: str) -> bool:
    signals = ["cf-turnstile", "g-recaptcha", "I'm not a robot",
               "Verification Required", "Access Denied", "blocked"]
    return any(s.lower() in html.lower() for s in signals)
```

### Tier 2 — Playwright + stealth (`scrapers/tier2/playwright_scraper.py`)

```python
"""
Tier 2: Browser automation with stealth. For JS-rendered SPAs and DataDome.
Use for: Amazon (some pages), BestBuy, NewEgg product pages that need JS.
         Cart-flow shipping cost extraction.
Proxy: Torch ISP sticky (for cart flows) or residential rotating.
"""
import asyncio, time
from playwright.async_api import async_playwright, BrowserContext
from playwright_stealth import stealth_async
from scrapers.base import ScrapeResult
from proxy.proxy_builder import build_sticky_proxy, build_rotating_proxy
from proxy.session_manager import SessionManager
from api.config import settings
import boto3, base64

async def scrape(url: str, domain: str, geo: str | None = None,
                 use_sticky: bool = False,
                 session_mgr: SessionManager | None = None) -> ScrapeResult:

    if use_sticky and session_mgr:
        session = session_mgr.get_or_create(domain, geo or "US",
                                             settings.torch_username,
                                             settings.torch_password)
        proxy_url, sid = build_sticky_proxy(
            settings.torch_username, settings.torch_password,
            country=geo, session_id=session["session_id"]
        )
        proxy_type = "isp_sticky"
    else:
        proxy_url = build_rotating_proxy(settings.torch_username,
                                          settings.torch_password, country=geo)
        sid = None
        proxy_type = "residential_rotating"

    start = time.time()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                proxy={"server": proxy_url},
                args=["--disable-blink-features=AutomationControlled"],
            )
            context: BrowserContext = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0.0.0 Safari/537.36",
                locale="en-US",
                timezone_id="America/New_York",
            )
            page = await context.new_page()
            await stealth_async(page)

            response = await page.goto(url, wait_until="domcontentloaded",
                                        timeout=30_000)
            await page.wait_for_timeout(1500 + __import__("random").randint(0, 1000))

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()
            captcha = _detect_captcha(html)

            # Capture screenshot → S3
            screenshot_b64 = await page.screenshot(full_page=False)
            s3_key = await _upload_screenshot(url, screenshot_b64)

            await browser.close()

        if session_mgr and sid:
            session_mgr.increment(domain, geo or "US")

        return ScrapeResult(
            url=url, success=response.status == 200 and not captcha,
            raw_html=html, http_status=response.status,
            load_time_ms=load_ms, captcha_detected=captcha,
            screenshot_path=s3_key,
            proxy_type=proxy_type, session_id=sid,
            tier_used=2,
        )
    except Exception as e:
        return ScrapeResult(url=url, success=False, error=str(e), tier_used=2)

async def _upload_screenshot(url: str, image_bytes: bytes) -> str:
    import hashlib, datetime
    s3 = boto3.client("s3")
    key = f"screenshots/{datetime.date.today()}/{hashlib.md5(url.encode()).hexdigest()}.png"
    s3.put_object(Bucket=settings.s3_evidence_bucket,
                  Key=key, Body=image_bytes, ContentType="image/png")
    return key

def _detect_captcha(html: str) -> bool:
    signals = ["cf-turnstile", "g-recaptcha", "I'm not a robot",
               "Verification Required", "Access Denied", "just a moment"]
    return any(s.lower() in html.lower() for s in signals)
```

### Tier 3 — Camoufox (`scrapers/tier3/camoufox_scraper.py`)

```python
"""
Tier 3: Camoufox — Firefox modified at C++ level.
Use for: Cloudflare Enterprise sites (Amazon product pages in some geos),
         Mouser Electronics, Akamai-protected targets.
         Reserved for targets where Tier 2 consistently fails.
Proxy: Torch residential with sticky session (Camoufox needs persistent context).
Cost: ~200MB RAM, slower. Use sparingly — ML optimizer gates this tier.
"""
import asyncio, time
from camoufox.async_api import AsyncCamoufox
from scrapers.base import ScrapeResult
from proxy.proxy_builder import build_sticky_proxy
from proxy.session_manager import SessionManager
from api.config import settings

async def scrape(url: str, domain: str, geo: str | None = None,
                 session_mgr: SessionManager | None = None) -> ScrapeResult:

    session = (session_mgr.get_or_create(domain, geo or "US",
                                          settings.torch_username,
                                          settings.torch_password)
               if session_mgr else {"session_id": None})

    proxy_url, sid = build_sticky_proxy(
        settings.torch_username, settings.torch_password,
        country=geo, session_id=session["session_id"]
    )

    start = time.time()
    try:
        async with AsyncCamoufox(
            headless=True,
            proxy={"server": proxy_url},
            os="windows",        # mimic Windows Firefox profile
            humanize=True,       # enable human-like mouse movement delays
        ) as browser:
            page = await browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=60_000)
            await page.wait_for_timeout(2000)

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()
            captcha = _detect_captcha(html)

            screenshot_bytes = await page.screenshot()
            # upload to S3 (reuse tier2 helper)
            from scrapers.tier2.playwright_scraper import _upload_screenshot
            s3_key = await _upload_screenshot(url, screenshot_bytes)

        if session_mgr and sid:
            session_mgr.increment(domain, geo or "US")

        return ScrapeResult(
            url=url, success=not captcha,
            raw_html=html if not captcha else None,
            load_time_ms=load_ms, captcha_detected=captcha,
            screenshot_path=s3_key,
            proxy_type="residential_sticky_camoufox",
            session_id=sid, tier_used=3,
        )
    except Exception as e:
        return ScrapeResult(url=url, success=False, error=str(e), tier_used=3)

def _detect_captcha(html: str) -> bool:
    signals = ["cf-turnstile", "challenge-form", "Checking if the site",
               "Please enable JS", "Verification Required"]
    return any(s.lower() in html.lower() for s in signals)
```

### Dispatcher (`scrapers/dispatcher.py`)

```python
"""
The dispatcher calls the ML router to get a routing decision,
then calls the appropriate scraper tier.
Falls back to the next tier on failure.
"""
from proxy.router import get_routing_decision
from scrapers.base import ScrapeResult
from scrapers.tier1 import cffi_scraper as t1
from scrapers.tier2 import playwright_scraper as t2
from scrapers.tier3 import camoufox_scraper as t3
from proxy.session_manager import SessionManager
from urllib.parse import urlparse
import tldextract

MAX_TIER_FALLBACKS = 3

# Domain → default starting tier (before ML overrides)
DOMAIN_TIER_HINTS = {
    "mouser.com":   2,   # known to block tier 1
    "amazon.com":   2,
    "bestbuy.com":  1,   # usually fine with curl_cffi
    "newegg.com":   1,
}

async def dispatch(url: str, geo: str | None,
                   session_mgr: SessionManager,
                   features: dict) -> ScrapeResult:

    domain = tldextract.extract(url).registered_domain
    decision = get_routing_decision(features)

    if decision["action"] == "abort":
        return ScrapeResult(url=url, success=False,
                            error="ML optimizer aborted — risk too high",
                            tier_used=0)

    proxy_type = decision["proxy_type"]
    use_sticky = proxy_type in ("isp_sticky", "residential_sticky_camoufox")

    # Determine starting tier
    base_tier = DOMAIN_TIER_HINTS.get(domain, 1)
    if decision["action"] == "switch_isp":
        base_tier = max(base_tier, 2)

    result = None
    for tier in range(base_tier, MAX_TIER_FALLBACKS + 1):
        if tier == 1:
            result = await t1.scrape(url, geo=geo)
        elif tier == 2:
            result = await t2.scrape(url, domain, geo=geo,
                                      use_sticky=use_sticky,
                                      session_mgr=session_mgr)
        else:
            result = await t3.scrape(url, domain, geo=geo,
                                      session_mgr=session_mgr)

        if result.success:
            result.proxy_type = proxy_type
            return result

        # Escalate on captcha
        if result.captcha_detected and tier < MAX_TIER_FALLBACKS:
            continue
        break

    return result or ScrapeResult(url=url, success=False,
                                   error="All tiers exhausted")
```

---

## 8. Database Schema

```sql
-- SKUs uploaded by the pricing manager
CREATE TABLE skus (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    internal_sku  TEXT NOT NULL,
    product_name  TEXT,
    target_geos   TEXT[],                         -- ['US', 'GB', 'SG']
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Competitor product URLs mapped to each SKU
CREATE TABLE competitor_urls (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sku_id     UUID NOT NULL REFERENCES skus(id) ON DELETE CASCADE,
    domain     TEXT NOT NULL,
    url        TEXT NOT NULL,
    geo        TEXT,                              -- which geo to simulate
    active     BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Every successful price extraction
CREATE TABLE price_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sku_id          UUID NOT NULL REFERENCES skus(id),
    competitor_url_id UUID REFERENCES competitor_urls(id),
    domain          TEXT NOT NULL,
    url             TEXT NOT NULL,
    price           NUMERIC(12, 4),
    currency        TEXT,
    price_usd       NUMERIC(12, 4),               -- normalized to USD
    stock_status    TEXT,                          -- in_stock / low_stock / out_of_stock
    shipping_cost   NUMERIC(12, 4),
    total_landed    NUMERIC(12, 4),               -- price_usd + shipping_cost
    geo             TEXT,
    confidence      NUMERIC(4, 3),                -- 0.000 – 1.000
    screenshot_s3   TEXT,
    tier_used       SMALLINT,
    proxy_type      TEXT,
    scraped_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX ON price_events (sku_id, scraped_at DESC);
CREATE INDEX ON price_events (domain, scraped_at DESC);

-- Raw request log — primary ML training table
CREATE TABLE request_logs (
    id                   BIGSERIAL PRIMARY KEY,
    sku_id               UUID REFERENCES skus(id),
    competitor_url_id    UUID REFERENCES competitor_urls(id),
    domain               TEXT NOT NULL,
    page_type            SMALLINT,                -- 0=product 1=cart 2=search
    proxy_type           TEXT,
    geo_country_code     TEXT,
    session_id           TEXT,
    session_request_n    INT,
    session_age_minutes  NUMERIC,
    http_status          SMALLINT,
    captcha_signal       BOOLEAN DEFAULT FALSE,
    load_time_ms         INT,
    response_size_bytes  INT,
    extraction_success   BOOLEAN NOT NULL,
    error_type           TEXT,                    -- "captcha" | "timeout" | "empty" | null
    tier_used            SMALLINT,
    created_at           TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX ON request_logs (domain, proxy_type, created_at);
CREATE INDEX ON request_logs (extraction_success, created_at);

-- ML routing decisions (audit log)
CREATE TABLE ml_routing_decisions (
    id            BIGSERIAL PRIMARY KEY,
    request_log_id BIGINT REFERENCES request_logs(id),
    block_risk    NUMERIC(5,4),
    action        TEXT,
    proxy_type    TEXT,
    model_version TEXT,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Alerts
CREATE TABLE alerts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sku_id          UUID NOT NULL REFERENCES skus(id),
    alert_type      TEXT NOT NULL,               -- 'undercut' | 'stockout_opportunity'
    domain          TEXT,
    our_price       NUMERIC(12, 4),
    competitor_price NUMERIC(12, 4),
    diff_pct        NUMERIC(6, 2),
    dismissed       BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX ON alerts (sku_id, created_at DESC);
```

---

## 9. API Design

### Core endpoints

```
POST   /api/v1/skus                     Upload SKU list (CSV or JSON)
GET    /api/v1/skus                     List all SKUs with latest prices
DELETE /api/v1/skus/{sku_id}            Remove SKU

POST   /api/v1/skus/{sku_id}/urls       Add competitor URL mapping
GET    /api/v1/skus/{sku_id}/urls       List URL mappings for SKU

POST   /api/v1/jobs/trigger             Trigger immediate crawl for SKU(s)
GET    /api/v1/jobs/{job_id}            Check job status

GET    /api/v1/prices/{sku_id}/history  Price history for one SKU (paginated)
GET    /api/v1/prices/latest            Latest prices for all SKUs

GET    /api/v1/alerts                   Active alerts (undercut / stockout oppt.)
PATCH  /api/v1/alerts/{alert_id}        Dismiss alert

GET    /api/v1/screenshots/{event_id}   Presigned S3 URL for evidence screenshot

GET    /api/v1/ml/risk-scores           Latest block risk scores by domain
GET    /api/v1/ml/routing-history       Recent routing decisions (for demo)

GET    /api/v1/proxy/usage              Torch proxy usage from Torch API
GET    /api/v1/health                   Health check
```

### Sample normalized price response

```json
{
  "sku_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "internal_sku": "RTX-4090-FE",
  "competitors": [
    {
      "domain":         "newegg.com",
      "url":            "https://www.newegg.com/...",
      "price":          1599.99,
      "currency":       "USD",
      "stock_status":   "in_stock",
      "shipping_cost":  0.00,
      "total_landed":   1599.99,
      "geo":            "US",
      "confidence":     0.97,
      "screenshot_url": "https://d2xxx.cloudfront.net/screenshots/...",
      "scraped_at":     "2026-06-10T14:32:00Z",
      "tier_used":      1,
      "proxy_type":     "residential_rotating"
    },
    {
      "domain":         "mouser.com",
      "url":            "https://www.mouser.com/...",
      "price":          1649.00,
      "currency":       "USD",
      "stock_status":   "out_of_stock",
      "shipping_cost":  12.50,
      "total_landed":   1661.50,
      "geo":            "US",
      "confidence":     0.91,
      "screenshot_url": "https://d2xxx.cloudfront.net/screenshots/...",
      "scraped_at":     "2026-06-10T14:33:00Z",
      "tier_used":      3,
      "proxy_type":     "residential_sticky_camoufox"
    }
  ]
}
```

---

## 10. Celery Task Pipeline

```
Celery Beat (every 4h)
    └── enqueue_all_due_checks()
            │
            ├─ For each (sku, competitor_url) pair:
            │     └── crawl_sku_competitor.delay(sku_id, competitor_url_id, geo)
            │
            └── [nightly 2 AM] retrain_proxy_model.delay()


crawl_sku_competitor(sku_id, competitor_url_id, geo):
    1. Build feature vector from Redis (domain history, session state)
    2. Call proxy router → routing decision + proxy_url
    3. Call dispatcher → ScrapeResult (auto-escalates tiers on failure)
    4. Write request_log (success or fail)
    5. Write ml_routing_decision
    6. If success:
        a. Run normalizer → price, stock, shipping, confidence
        b. Write price_event
        c. Call evaluate_alerts.delay(price_event_id)
        d. If confidence < 0.6 → flag for review
    7. If fail after all tiers:
        a. Log failure
        b. If domain block_rate_7d > 0.5 → alert ops
```

---

## 11. Confidence Scoring

```python
# normalizer/confidence_scorer.py

def compute_confidence(result: ScrapeResult, price: float | None,
                       stock: str | None) -> float:
    score = 1.0

    if result.http_status != 200:       score -= 0.5
    if result.captcha_detected:          score -= 0.4
    if price is None:                    score -= 0.4
    if stock is None:                    score -= 0.1
    if result.load_time_ms and result.load_time_ms > 10_000:
                                         score -= 0.1
    if result.response_size_bytes and result.response_size_bytes < 5_000:
                                         score -= 0.2   # probably a block page

    # Tier bonus: tier3 (Camoufox) is more reliable on hard targets
    if result.tier_used == 3:            score += 0.05
    if result.tier_used == 1 and price:  score += 0.05  # fast + got data = high confidence

    return round(max(0.0, min(1.0, score)), 3)
```

---

## 12. Development Timeline

| Week | Dates | Goals |
|---|---|---|
| 1 | Jun 11–15 | Docker Compose up. FastAPI skeleton + DB migrations. Torch proxy auth working in curl_cffi. Tier 1 scraper extracts price from Newegg. |
| 2 | Jun 16–20 | Tier 2 Playwright + stealth for Amazon. Tier 3 Camoufox for Mouser. All 3 tiers tested against real targets. Dispatcher + fallback logic. |
| 3 | Jun 21–25 | Celery pipeline end-to-end. Normalizer (price, stock, shipping). Confidence scorer. Alert engine (undercut + stockout). S3 screenshots. |
| 4 | Jun 26–30 | FastAPI routes complete. React dashboard: price table, alert feed, evidence viewer. First data in DB from 50 real SKUs. |
| 5 | Jul 1–6 | ML model: feature engineering, XGBoost train on first request logs. Predictor integrated into router. SHAP explanation visible in dashboard. |
| 6 | Jul 7–11 | Stress test 50–100 SKUs across 3 competitor domains. Tune ML thresholds. Fix extraction rules. Terraform deploy to EC2. Demo rehearsal. |
| 7 | Jul 12 | **Grand Final** — Live demo. Show: SKU upload → crawl → price extracted via Torch proxy → alert fired → ML routing decision visible. |

---

## Appendix — Environment Variables

```bash
# .env.example

# PostgreSQL
POSTGRES_USER=pricesync
POSTGRES_PASSWORD=changeme
POSTGRES_DB=pricesync
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/0

# Torch Labs
TORCH_USERNAME=your_torch_username
TORCH_PASSWORD=your_torch_password
TORCH_API_KEY=your_torch_api_key

# AWS
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=ap-southeast-1
S3_EVIDENCE_BUCKET=pricesync-evidence-prod
S3_FRONTEND_BUCKET=pricesync-dashboard-prod

# App
SECRET_KEY=changeme_32_chars_minimum
ENVIRONMENT=development    # or production
LOG_LEVEL=INFO
```
