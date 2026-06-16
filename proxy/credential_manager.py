"""Proxy credential lifecycle manager.

This is the piece that was missing — the thing that turns the "black box" proxy
into a self-managing credential pool.

What it does, in plain terms:
  * The scrapers need a proxy username + password to talk to the Torch gateway.
  * Those credentials come from a Torch "sub-user" that you provision via the
    reseller API (see proxy/torch_client.py).
  * Sub-users run out: residential ones burn through their GB balance, ISP ones
    expire after a time window.
  * This manager keeps a live, healthy set of credentials in Redis, and renews
    them automatically:
        - provision  -> create the sub-user the first time
        - refresh    -> top up balance (residential) / extend expiry (ISP)
        - re-provision when a sub-user can no longer be renewed.

Two ways it is driven:
  1. `resolve_proxy_credentials(kind)` — called by the scrapers. Fast path: reads
     the cached credentials from Redis. Cold start only: provisions once.
  2. `refresh_all()` — called by a Celery beat task every few minutes so renewals
     happen ahead of time, off the hot path.

SAFETY: everything here is behind the `TORCH_AUTO_PROVISION` flag (default OFF).
With it off, the manager simply returns the static `TORCH_USERNAME`/`TORCH_PASSWORD`
from the environment — i.e. exactly today's behaviour, nothing changes. Turn the
flag on only once the reseller API values in `.env` are confirmed.
"""

from __future__ import annotations

import json
import logging
import secrets
import time
from dataclasses import asdict, dataclass

import redis

from api.config import settings
from proxy.torch_client import TorchAPIError, TorchClient

logger = logging.getLogger(__name__)

# Valid kinds the rest of the app asks for.
KIND_RESIDENTIAL = "residential"
KIND_ISP = "isp"
VALID_KINDS = (KIND_RESIDENTIAL, KIND_ISP)

# How many days each ISP "payTerms" value buys (used to track local expiry).
PAY_TERM_DAYS = {
    "monthly": 30,
    "quarterly": 90,
    "semi-annually": 180,
    "annually": 365,
}
DEFAULT_EXTEND_DAYS = 30  # Torch default extend is 30 days when payTerms omitted.


@dataclass
class ProxyCredential:
    """A usable proxy credential plus the bookkeeping needed to renew it."""

    kind: str
    username: str
    password: str
    user_id: str | None = None
    # ISP only: epoch seconds when the sub-user expires (None = no time expiry).
    expires_at: float | None = None
    # Residential only: GB of data left (None = unknown / not tracked).
    data_gb_remaining: float | None = None
    created_at: float = 0.0
    # "static" (from env) or "provisioned" (created via reseller API).
    source: str = "provisioned"

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, raw: str | bytes) -> "ProxyCredential":
        return cls(**json.loads(raw))


def _gen_isp_username() -> str:
    # ISP usernames must be 10-15 chars. "tbf" + 10 hex = 13 chars.
    return f"tbf{secrets.token_hex(5)}"


def _gen_isp_password() -> str:
    # ISP passwords must be exactly 10 chars. token_hex(5) = 10 hex chars.
    return secrets.token_hex(5)


class CredentialManager:
    def __init__(self, redis_client: redis.Redis, client: TorchClient | None = None) -> None:
        self.redis = redis_client
        self.client = client or TorchClient()

    # --------------------------------------------------------------- redis I/O
    def _key(self, kind: str) -> str:
        return f"proxy_cred:{kind}"

    def _load(self, kind: str) -> ProxyCredential | None:
        raw = self.redis.get(self._key(kind))
        if not raw:
            return None
        try:
            return ProxyCredential.from_json(raw)
        except (ValueError, TypeError):
            return None

    def _store(self, cred: ProxyCredential) -> None:
        self.redis.set(self._key(cred.kind), cred.to_json())

    # --------------------------------------------------------------- enabled
    def _kind_enabled(self, kind: str) -> bool:
        """Whether auto-provisioning is wired up for this kind.

        Residential is the active product today. ISP stays off until its product
        name is configured, so we don't spam failed ISP create calls.
        """
        if kind == KIND_ISP:
            return bool(settings.torch_isp_product_name)
        return True

    # --------------------------------------------------------------- health
    def _healthy(self, cred: ProxyCredential) -> bool:
        if cred.kind == KIND_ISP:
            if cred.expires_at is None:
                return True  # can't tell — assume ok, beat job will sort it out
            margin = settings.torch_isp_refresh_margin_days * 86400
            return (cred.expires_at - time.time()) > margin
        # residential
        if cred.data_gb_remaining is None:
            return True  # unknown balance — assume ok
        return cred.data_gb_remaining > settings.torch_residential_min_gb

    # --------------------------------------------------------------- static
    def _static_credential(self, kind: str) -> ProxyCredential:
        # ISP proxies may have separate credentials from residential.
        if kind == KIND_ISP and settings.torch_isp_username:
            username = settings.torch_isp_username
            password = settings.torch_isp_password
        else:
            username = settings.torch_username
            password = settings.torch_password
        return ProxyCredential(
            kind=kind,
            username=username,
            password=password,
            source="static",
            created_at=time.time(),
        )

    # --------------------------------------------------------------- provision
    def provision(self, kind: str) -> ProxyCredential:
        """Create a brand-new sub-user via the reseller API and cache it."""
        if kind == KIND_ISP:
            username = _gen_isp_username()
            password = _gen_isp_password()
            res = self.client.create_isp_user(
                username,
                password,
                proxy_amount=settings.torch_isp_proxy_amount,
                country=settings.torch_isp_country,
                product=settings.torch_isp_product_name,
                pay_terms=settings.torch_isp_pay_terms,
                auth_type=settings.torch_isp_auth_type or None,
            )
            days = PAY_TERM_DAYS.get(settings.torch_isp_pay_terms, DEFAULT_EXTEND_DAYS)
            cred = ProxyCredential(
                kind=kind,
                username=res["username"],
                password=res["password"],
                user_id=str(res.get("user_id") or res["username"]),
                expires_at=time.time() + days * 86400,
                created_at=time.time(),
            )
        else:  # residential
            res = self.client.create_residential_user(
                data_gb=settings.torch_residential_alloc_gb
            )
            if not res.get("username") or not res.get("password"):
                raise TorchAPIError(
                    f"residential create returned no credentials: {res.get('_raw')}"
                )
            cred = ProxyCredential(
                kind=kind,
                username=str(res["username"]),
                password=str(res["password"]),
                user_id=str(res.get("user_id") or res["username"]),
                data_gb_remaining=(
                    float(res["data_gb"]) if res.get("data_gb") is not None else None
                ),
                created_at=time.time(),
            )

        self._store(cred)
        logger.info("Provisioned new %s proxy sub-user (user_id=%s)", kind, cred.user_id)
        return cred

    # --------------------------------------------------------------- refresh
    def refresh(self, cred: ProxyCredential) -> ProxyCredential:
        """Renew an existing sub-user. Falls back to provisioning a new one."""
        try:
            if cred.kind == KIND_ISP:
                self.client.extend_isp_user(cred.user_id, settings.torch_isp_pay_terms)
                days = PAY_TERM_DAYS.get(settings.torch_isp_pay_terms, DEFAULT_EXTEND_DAYS)
                base = max(cred.expires_at or time.time(), time.time())
                cred.expires_at = base + days * 86400
                self._store(cred)
                logger.info("Extended ISP sub-user %s", cred.user_id)
                return cred

            # residential: top up balance, then re-read the real remaining balance
            self.client.add_residential_balance(
                cred.user_id, settings.torch_residential_refill_gb
            )
            try:
                view = self.client.view_residential_user(cred.username)
                if view.get("data_gb") is not None:
                    cred.data_gb_remaining = float(view["data_gb"])
                else:
                    cred.data_gb_remaining = (
                        (cred.data_gb_remaining or 0.0)
                        + settings.torch_residential_refill_gb
                    )
            except TorchAPIError:
                cred.data_gb_remaining = (
                    (cred.data_gb_remaining or 0.0) + settings.torch_residential_refill_gb
                )
            self._store(cred)
            logger.info("Topped up residential sub-user %s", cred.user_id)
            return cred
        except TorchAPIError as exc:
            logger.warning(
                "Refresh failed for %s sub-user %s (%s) — provisioning a new one",
                cred.kind, cred.user_id, exc,
            )
            return self.provision(cred.kind)

    # --------------------------------------------------------------- public
    def get_active(self, kind: str) -> ProxyCredential:
        """Return a usable credential for `kind`, provisioning/refreshing as needed.

        Never raises: on any reseller-API failure it falls back to the static env
        credentials so scraping still attempts rather than hard-failing.
        """
        if kind not in VALID_KINDS:
            raise ValueError(f"unknown proxy kind {kind!r}")

        if (
            not settings.torch_auto_provision
            or not self.client.is_configured
            or not self._kind_enabled(kind)
        ):
            return self._static_credential(kind)

        try:
            cred = self._load(kind)
            if cred is None:
                return self.provision(kind)
            if not self._healthy(cred):
                return self.refresh(cred)
            return cred
        except TorchAPIError as exc:
            logger.error(
                "Could not obtain provisioned %s credentials (%s) — using static env creds",
                kind, exc,
            )
            return self._static_credential(kind)

    def refresh_all(self) -> dict:
        """Ensure every kind has healthy credentials. Called by the beat task."""
        out: dict[str, str] = {}
        if not settings.torch_auto_provision or not self.client.is_configured:
            return {"skipped": "auto-provision disabled or no API key"}
        for kind in VALID_KINDS:
            if not self._kind_enabled(kind):
                out[kind] = "disabled"
                continue
            try:
                cred = self._load(kind)
                if cred is None:
                    self.provision(kind)
                    out[kind] = "provisioned"
                elif not self._healthy(cred):
                    self.refresh(cred)
                    out[kind] = "refreshed"
                else:
                    out[kind] = "healthy"
            except TorchAPIError as exc:
                logger.error("refresh_all failed for %s: %s", kind, exc)
                out[kind] = f"error: {exc}"
        return out

    def status(self) -> dict:
        """Non-secret status for the dashboard/health (never returns passwords)."""
        out: dict[str, dict] = {}
        for kind in VALID_KINDS:
            cred = self._load(kind)
            if cred is None:
                out[kind] = {"configured": settings.torch_auto_provision, "active": False}
                continue
            out[kind] = {
                "active": True,
                "source": cred.source,
                "user_id": cred.user_id,
                "username_masked": (cred.username[:4] + "***") if cred.username else None,
                "expires_at": cred.expires_at,
                "data_gb_remaining": cred.data_gb_remaining,
                "healthy": self._healthy(cred),
            }
        return out


# --------------------------------------------------------------------------- #
# Module-level convenience used by the scrapers (which don't carry a redis client)
# --------------------------------------------------------------------------- #
_redis_client: redis.Redis | None = None
_manager: CredentialManager | None = None


def _get_manager() -> CredentialManager:
    global _redis_client, _manager
    if _manager is None:
        _redis_client = redis.from_url(settings.redis_url)
        _manager = CredentialManager(_redis_client)
    return _manager


def resolve_proxy_credentials(kind: str) -> tuple[str, str]:
    """Return (username, password) for the given proxy kind.

    Safe and total: with auto-provision off (the default) this returns the static
    env credentials, so existing behaviour is unchanged.
    """
    try:
        cred = _get_manager().get_active(kind)
        return cred.username, cred.password
    except Exception:  # never let credential resolution break a scrape
        logger.warning("resolve_proxy_credentials(%s) failed — using static env", kind, exc_info=True)
        if kind == KIND_ISP and settings.torch_isp_username:
            return settings.torch_isp_username, settings.torch_isp_password
        return settings.torch_username, settings.torch_password
