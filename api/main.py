from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import settings
from api.routers import alerts, health, jobs, ml, prices, proxy, screenshots, skus

app = FastAPI(title="PriceSync API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.api_prefix
app.include_router(health.router, prefix=prefix)
app.include_router(skus.router, prefix=prefix)
app.include_router(prices.router, prefix=prefix)
app.include_router(alerts.router, prefix=prefix)
app.include_router(jobs.router, prefix=prefix)
app.include_router(screenshots.router, prefix=prefix)
app.include_router(ml.router, prefix=prefix)
app.include_router(proxy.router, prefix=prefix)
