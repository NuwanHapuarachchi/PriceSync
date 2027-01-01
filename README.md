# ProxyMaze — PriceSync

> Proxy-aware competitive price intelligence with adaptive scraping, evidence capture, and ML-assisted routing.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

ProxyMaze is the repository for **PriceSync**, Team ByteForce's ProxyMaze '26 Grand Final project. It tracks competitor product pages across regions, chooses an appropriate Torch proxy strategy, escalates through browser-based scraping tiers, extracts and validates price data, stores evidence, and raises actionable pricing alerts.

The system is built for the part of price monitoring that simple HTTP polling misses: geo-specific pages, anti-bot defenses, changing storefront markup, unreliable extractions, and the cost of using premium proxy routes unnecessarily.

## Table of contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [How the pipeline works](#how-the-pipeline-works)
- [Torch proxy integration](#torch-proxy-integration)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Using PriceSync](#using-pricesync)
- [API overview](#api-overview)
- [Development](#development)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Current limitations](#current-limitations)
- [Contributing](#contributing)
- [Security](#security)
- [Team](#team)
- [License](#license)

## What it does

- Tracks internal SKUs against one or more competitor product URLs.
- Supports geo-targeted checks through Torch regional residential gateways.
- Uses an ML model, with a rule-based fallback, to estimate per-domain block risk.
- Selects rotating residential, sticky residential, or ISP proxy behavior according to risk and configuration.
- Escalates from Playwright to Camoufox when a page is blocked or a price cannot be extracted. A faster `curl_cffi` tier is available but disabled by default.
- Extracts price, currency, stock, shipping, quantity, and quantity-break data with domain-specific and structured-data extractors.
- Optionally uses an OpenAI-compatible LLM as a guarded fallback for difficult pages.
- Rejects implausible prices, computes confidence, normalizes supported currencies to USD, and calculates landed cost.
- Captures screenshots and request metadata for auditability.
- Creates undercut, price-drop, and stockout-opportunity alerts.
- Exposes operations, routing history, schedules, proxy health, and results in a React dashboard.

## Architecture

![ProxyMaze deployment architecture](images/deployment.png)

_Deployment architecture: the current Docker Compose MVP on AWS and its path toward independently scalable services._

| Component | Responsibility |
|---|---|
| FastAPI | SKU, price, alert, job, schedule, proxy, screenshot, ML, and health endpoints |
| PostgreSQL | Product catalog, competitor URLs, price history, request logs, routing decisions, schedules, and alerts |
| Redis | Celery broker/backend, job progress, RedBeat schedules, proxy sessions, locks, and credential cache |
| Celery workers | Execute crawls, persist results, evaluate alerts, and retrain the routing model |
| Torch proxy layer | Build geo-targeted rotating/sticky credentials and manage residential/ISP sub-users |
| Scraper dispatcher | Route each request through the configured scraping tiers |
| Extractor chain | Parse trusted domain selectors, structured data, generic markup, and optional LLM output |
| React dashboard | Operate SKUs, jobs, schedules, alerts, proxies, and scraper/ML diagnostics |

## How the pipeline works

1. **Register a product.** An operator creates a SKU, its own selling price, target geographies, and competitor URLs.
2. **Enqueue a crawl.** A crawl starts manually through the API/dashboard, from a saved schedule, or from the default four-hour Celery Beat job.
3. **Estimate block risk.** The router uses the trained XGBoost model when available. Until enough data exists, it falls back to recent seven-day block and CAPTCHA rates.
4. **Choose a proxy strategy.** Low-risk requests use rotating residential proxies. Higher-risk requests request a sticky ISP route; if no ISP gateway is configured, Tier 2 falls back safely to sticky residential.
5. **Fetch and escalate.** By default, Playwright (Tier 2) loads the page and captures evidence. Any blocked response, error, or missing required price escalates to Camoufox (Tier 3). Tier 1 `curl_cffi` can be enabled explicitly.
6. **Extract data.** Known sites use bespoke or schema.org/meta extractors. Unknown sites use the generic extractor, or the optional LLM-first path when enabled.
7. **Validate the result.** CAPTCHA pages are rejected, confidence is scored, and prices that diverge implausibly from the SKU price or recent history are discarded.
8. **Persist and alert.** Price events, request telemetry, routing decisions, proxy metadata, and screenshots are saved in one transaction; the alert engine then checks for competitor undercuts, price drops, and stockout opportunities.
9. **Learn from outcomes.** Request logs feed the nightly routing-model retrain, helping future crawls choose a more appropriate route for each domain.

## Torch proxy integration

![ProxyMaze proxy architecture](images/proxy.png)

_Proxy request flow from the Celery worker through risk-based routing, Torch gateways, session management, and outcome feedback._

> The diagram is a conceptual overview. The tables and configuration notes below describe the current implementation defaults and exact routing thresholds.

### Residential routing

The scraper connects through a Torch gateway using a URL equivalent to:

```text
http://<username>:<password-with-targeting>@<regional-gateway>:<port>
```

For Torch Standard residential proxies, country and session targeting are appended to the password by default:

```text
Rotating: user : password-country-us @ nsstandard.x.proxiess.com:9000
Sticky:   user : password-country-us_session-a1b2c3d4 @ nsstandard.x.proxiess.com:9000
```

- With no session ID, a new connection can receive a new residential exit IP.
- A sticky session reuses the same ID for a domain/country pair.
- Session state is shared through Redis and retired after 50 requests, 60 minutes, or a detected block.
- The default gateway map sends US/CA, European, and Asian targets to their respective regional gateways.

### Risk-based routing

| Predicted block risk | Router action | Requested proxy behavior |
|---:|---|---|
| `< 0.25` | `proceed` | Current/default residential route |
| `0.25–0.49` | `rotate` | Fresh rotating residential route |
| `0.50–0.69` | `switch_isp` | Sticky ISP; sticky residential fallback |
| `0.70–0.84` | `slow_down` | Sticky ISP plus browser warm-up; sticky residential fallback |
| `≥ 0.85` | `abort` | Skip the request, except for a 5% exploration probe |

Aborts require at least 10 recent samples; smaller samples are capped below the abort boundary. This prevents a new or sparsely observed domain from being permanently excluded.

### Scraping tiers

| Tier | Engine | Default state | Proxy behavior |
|---:|---|---|---|
| 1 | `curl_cffi` | Disabled (`SCRAPER_MIN_TIER=2`) | Rotating residential |
| 2 | Playwright / Chromium | Enabled | Rotating residential, real ISP when configured, otherwise sticky residential for elevated risk |
| 3 | Camoufox / Firefox | Enabled fallback | Sticky residential |

### Credential lifecycle

Static credentials are the safe default. With `TORCH_AUTO_PROVISION=false`, the application reads credentials directly from the environment.

Optional auto-provisioning uses the Torch reseller API to create and refresh sub-users. Residential credentials are refilled according to remaining data; ISP credentials are extended before expiry. The refresh task runs every 15 minutes and the dashboard/API expose masked status only—passwords are never returned.

> Enable auto-provisioning only after confirming the reseller base URLs, product paths, and ISP product name for your Torch account. Incorrect values can consume credits or repeatedly fail provisioning.

For a longer plain-language explanation, see [proxyExplanation.md](proxyExplanation.md).

## Quick start

### Prerequisites

- Docker Engine with Docker Compose v2
- Git
- Node.js 20+ and npm for the dashboard
- Valid Torch proxy credentials for real competitor crawls

### 1. Clone and configure

```bash
git clone https://github.com/NuwanHapuarachchi/ProxyMaze.git
cd ProxyMaze
cp .env.example .env
```

At minimum, set the following values in `.env`:

```dotenv
TORCH_USERNAME=your_torch_username
TORCH_PASSWORD=your_torch_password
SECRET_KEY=replace_with_a_long_random_value
```

Keep `TORCH_AUTO_PROVISION=false` unless the reseller API settings have been verified. Docker Compose overrides the database and Redis hostnames automatically.

### 2. Start the backend

```bash
docker compose up --build -d
docker compose ps
```

The first API start runs all Alembic migrations. Verify the stack:

```bash
curl http://localhost:8000/api/v1/health
```

Expected services:

- API and Swagger UI: <http://localhost:8000/docs>
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

### 3. Start the dashboard

```bash
cd dashboard
cp .env.example .env
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to the local backend. If `SECRET_KEY` is not the development default, set the same value as `VITE_API_KEY` in `dashboard/.env`.

### Stop the stack

```bash
docker compose down
```

Add `-v` only when you intentionally want to delete PostgreSQL, Redis, and model volumes.

## Configuration

Common deployment settings and comments live in [.env.example](.env.example); application defaults are defined in `api/config.py`.

| Variable | Purpose | Default |
|---|---|---|
| `TORCH_USERNAME`, `TORCH_PASSWORD` | Static residential proxy credentials | Empty |
| `TORCH_HOST_RESIDENTIAL`, `TORCH_PORT_RESIDENTIAL` | Default residential gateway | Torch Standard US gateway, `9000` |
| `TORCH_RESIDENTIAL_GATEWAY_MAP` | Country-to-regional-gateway mapping | US/CA, EU, and Asia mappings |
| `TORCH_HOST_ISP`, `TORCH_PORT_ISP` | Dedicated ISP gateway | Unconfigured |
| `TORCH_ISP_USERNAME`, `TORCH_ISP_PASSWORD` | Separate ISP credentials | Falls back to residential credentials |
| `TORCH_AUTO_PROVISION` | Enable reseller API credential lifecycle | `false` |
| `SCRAPER_MIN_TIER` | Lowest enabled scraper tier | `2` |
| `CAPTURE_EXIT_IP` | Record a best-effort proxy exit IP after crawls | `true` |
| `SECRET_KEY` | API key expected in `X-API-Key` outside default dev mode | Insecure development value |
| `CORS_ORIGINS` | Comma-separated browser origins | `http://localhost:5173` |
| `LLM_EXTRACTOR_ENABLED` | Enable optional LLM extraction fallback | `false` |
| `LLM_EXTRACTOR_BASE_URL` | OpenAI-compatible API base URL | Gemini-compatible URL in the example file |
| `LLM_EXTRACTOR_MODEL` | Extraction model name | `gemini-2.5-flash` in the example file |
| `OPENROUTER_API_KEY` | Bearer token used for the configured compatible endpoint | Empty |

Production mode refuses the default PostgreSQL password and `SECRET_KEY`.

## Using PriceSync

### Create a tracked SKU

When authentication is enabled, add `-H "X-API-Key: $SECRET_KEY"` to API requests.

```bash
curl -X POST http://localhost:8000/api/v1/skus \
  -H "Content-Type: application/json" \
  -d '{
    "internal_sku": "GPU-001",
    "product_name": "Example Graphics Card",
    "our_price": 599.99,
    "target_geos": ["US"],
    "competitor_urls": [
      {
        "domain": "newegg.com",
        "url": "https://www.newegg.com/example-product/p/EXAMPLE",
        "geo": "US"
      }
    ]
  }'
```

### Trigger all active crawls

```bash
curl -X POST http://localhost:8000/api/v1/jobs/trigger \
  -H "Content-Type: application/json" \
  -d '{"all_active": true}'
```

The response contains a `job_id`. Check progress with:

```bash
curl http://localhost:8000/api/v1/jobs/<job_id>
```

### Read the latest results

```bash
curl http://localhost:8000/api/v1/prices/latest
curl http://localhost:8000/api/v1/alerts
curl http://localhost:8000/api/v1/ml/routing-history
curl http://localhost:8000/api/v1/proxy/credentials
```

All of these operations are also available in the dashboard.

## API overview

All routes use the `/api/v1` prefix. The health endpoint is public; every other router requires `X-API-Key` when `SECRET_KEY` differs from the development default.

| Area | Representative endpoints |
|---|---|
| Health | `GET /health` |
| SKUs | `GET/POST /skus`, `PATCH/DELETE /skus/{id}` |
| Competitor URLs | `GET/POST /skus/{id}/urls`, `PATCH/DELETE /skus/{id}/urls/{url_id}` |
| Prices | `GET /prices/latest`, `GET /prices/{sku_id}/history` |
| Jobs | `POST /jobs/trigger`, `GET /jobs`, `GET /jobs/{job_id}` |
| Schedules | `GET/POST /schedules`, `PATCH/DELETE /schedules/{id}`, `POST /schedules/{id}/run-now` |
| Alerts | `GET /alerts`, `PATCH /alerts/{id}` |
| Evidence | `GET /screenshots/{event_id}` |
| Proxy operations | `GET /proxy/credentials`, `POST /proxy/credentials/refresh` |
| ML diagnostics | `GET /ml/risk-scores`, `GET /ml/routing-history` |

Interactive OpenAPI documentation is available at `/docs` while the API is running.

## Development

### Python environment

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python -m camoufox fetch
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`.

Start PostgreSQL and Redis with Docker, then run processes locally:

```bash
docker compose up -d postgres redis
alembic upgrade head
uvicorn api.main:app --reload
celery -A workers worker --loglevel=info --concurrency=2
celery -A workers beat --loglevel=info --scheduler redbeat.RedBeatScheduler
```

### Tests

```bash
python -m pytest tests/unit
python -m pytest tests/integration
```

Integration tests require the services and test database described in [tests/conftest.py](tests/conftest.py). The GitHub Actions workflow runs the unit suite on Python 3.12.

Build the dashboard before submitting frontend changes:

```bash
cd dashboard
npm ci
npm run build
```

## Deployment

### Docker Compose

The production Compose file expects externally managed PostgreSQL and Redis endpoints in its environment file:

```bash
ENV_FILE=/opt/pricesync/.env docker compose -f docker-compose.prod.yml up -d --build
```

It runs two Uvicorn workers, two Celery worker processes, RedBeat scheduling, health checks, restart policies, and a shared model-artifact volume.

### AWS infrastructure

The [infra](infra/) Terraform stack provisions:

- VPC networking and security groups
- PostgreSQL on RDS
- Redis on ElastiCache
- EC2 compute for the API and workers
- S3 buckets for evidence and dashboard assets
- Optional CloudFront delivery for the dashboard

Start from the example variable files and review every value before applying:

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars
cp secrets.auto.tfvars.example secrets.auto.tfvars
terraform init
terraform plan
terraform apply
```

Do not commit populated `.env`, `terraform.tfvars`, or `secrets.auto.tfvars` files.

## Project structure

```text
ProxyMaze/
├── api/          FastAPI application, models, schemas, routers, and services
├── dashboard/    React 19 + Vite operations dashboard
├── extractors/   Domain, structured-data, generic, and LLM extractors
├── infra/        AWS Terraform modules
├── migrations/   Alembic database migrations
├── ml/           Block-risk features, XGBoost training, and prediction
├── normalizer/   Price, shipping, stock, quantity-break, and confidence parsing
├── proxy/        Torch URL building, routing, sessions, locks, and credentials
├── scrapers/     Dispatcher plus curl_cffi, Playwright, and Camoufox tiers
├── workers/      Celery application and crawl/schedule/retrain tasks
├── tests/        Unit and integration tests
└── scripts/      Operational helper scripts
```

## Current limitations

- A dedicated ISP route is used only when `TORCH_HOST_ISP` and `TORCH_PORT_ISP` are configured. Otherwise elevated-risk Tier 2 crawls use sticky residential proxies.
- Tier 3 Camoufox currently uses sticky residential proxies, not the dedicated ISP gateway.
- Currency normalization uses a small static conversion table rather than live exchange rates.
- The Terraform deployment path targets AWS and has not been abstracted for other cloud providers.
- The deploy workflow builds images but still requires registry push and target deployment wiring.
- The LLM extractor is optional and disabled by default; deterministic extraction remains the normal path.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup,
testing, and pull-request expectations. By participating, you agree to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Security

Do not report vulnerabilities or exposed credentials in public issues. Follow the
private reporting process in [SECURITY.md](SECURITY.md).

## Team

Built by **Team ByteForce** for the ProxyMaze '26 Grand Final.

Repository contributors:

- [Nuwan Dhananjaya Hapuarachchi](https://github.com/NuwanHapuarachchi)
- [Himeth Walgampaya](https://github.com/HimethW)
- Sahas Eashan

## License

ProxyMaze is open source under the [MIT License](LICENSE).
Third-party names and logos are subject to the terms described in [NOTICE](NOTICE).
