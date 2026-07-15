"""Torch Labs reseller management API client.

This is the "control plane" for proxies. Torch's reseller API (proxiesapi.xyz)
does NOT hand you a short-lived OAuth access-token/refresh-token pair. Instead you
authenticate with a single long-lived reseller **Bearer API key** and manage
"sub-users". Each sub-user IS a set of proxy credentials (username + password) that
you then plug into the proxy gateway when scraping.

The lifecycle the rest of the app cares about:

  1. CREATE a sub-user  -> you get back proxy credentials (the "proxy key").
  2. USE the credentials against the gateway (resi.../isp... host:port).
  3. When the sub-user runs low (residential = data balance) or expires
     (ISP = time-based), RENEW it:
        - residential -> add_balance  (top up GB)
        - ISP         -> extend       (push the expiry date out)  <-- the "refresh"
     If renewal is impossible (sub-user gone), CREATE a fresh one.

Docs: https://docs.proxiesapi.xyz  /  https://torchlabs.readme.io/reference

NOTE ON UNKNOWNS: several exact values (the ISP base host, which residential
product you purchased, the create-request body fields, and the response field
names) are not fully pinned down in the public docs. They are exposed as config
settings with safe placeholder defaults and marked `# TODO(torch)`. See
`PROXY_SETUP.md` for the list of values to confirm. Response parsing is
deliberately defensive (tries several likely key names) so a small naming
difference does not crash provisioning.
"""

from __future__ import annotations

import logging

import httpx

from api.config import settings

logger = logging.getLogger(__name__)


class TorchAPIError(RuntimeError):
    """Raised when a Torch reseller API call fails."""


def _first(d: dict, *keys, default=None):
    """Return the first present, non-None value among `keys` from dict `d`.

    Torch's response field names are not fully documented, so we look under a few
    likely spellings (e.g. user_id / userId / id) before giving up.
    """
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    # Some APIs nest the payload under "data" or "result"
    for wrapper in ("data", "result", "user"):
        inner = d.get(wrapper)
        if isinstance(inner, dict):
            for k in keys:
                if k in inner and inner[k] is not None:
                    return inner[k]
    return default


class TorchClient:
    """Synchronous client for the Torch reseller management API.

    Synchronous on purpose: it is driven from Celery tasks (the credential-refresh
    beat job) and from one-time cold-start provisioning. The hot scraping path never
    calls Torch directly — it reads already-provisioned credentials from Redis.
    """

    def __init__(self, timeout: float = 30.0) -> None:
        self.api_key = settings.torch_api_key
        self.timeout = timeout

        # Residential ("data-based") product — e.g. premium / smart / elite.
        self.res_base = settings.torch_reseller_base_residential.rstrip("/")
        self.res_path = settings.torch_residential_product.strip("/")

        # ISP ("time-based") product — tl-isps.
        self.isp_base = settings.torch_reseller_base_isp.rstrip("/")
        self.isp_path = settings.torch_isp_product_path.strip("/")

    # ----------------------------------------------------------------- helpers
    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _headers(self, json_body: bool = False) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    def _request(
        self,
        method: str,
        base: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
    ) -> dict:
        if not self.is_configured:
            raise TorchAPIError("TORCH_API_KEY is not set — cannot call the reseller API")

        url = f"{base}/proxy_api/v1/{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.request(
                    method,
                    url,
                    headers=self._headers(json_body=json is not None),
                    json=json,
                    params=params,
                )
        except httpx.HTTPError as exc:  # network / DNS / timeout
            raise TorchAPIError(f"network error calling {method} {url}: {exc}") from exc

        if resp.status_code >= 400:
            # Bodies may echo credentials or account details. Keep them out of
            # exceptions because callers log these messages.
            raise TorchAPIError(f"{method} {url} -> HTTP {resp.status_code}")

        try:
            return resp.json()
        except ValueError:
            # Some endpoints return an empty/plain body on success (e.g. 201 extend).
            return {"_raw": resp.text, "_status": resp.status_code}

    # ------------------------------------------------------- residential (GB)
    def create_residential_user(self, data_gb: float | None = None) -> dict:
        """Provision a residential sub-user. Returns {user_id, username, password, data_gb}.

        The premium/smart create endpoint generates the credentials and returns them.
        Request body fields are not fully documented; we send `data_gb` which the
        add_balance endpoint also uses. # TODO(torch): confirm the create body.
        """
        body: dict = {}
        if data_gb is not None:
            body["data_gb"] = data_gb
        raw = self._request("POST", self.res_base, f"{self.res_path}/users/create", json=body)
        return {
            "user_id": _first(raw, "user_id", "userId", "id"),
            # Gateway username may be the returned username or fall back to user_id.
            "username": _first(raw, "username", "user", "user_id", "userId", "id"),
            "password": _first(raw, "password", "pass"),
            "data_gb": _first(raw, "data_gb", "dataGb", "balance_gb", default=data_gb),
            "_raw": raw,
        }

    def view_residential_user(self, username: str) -> dict:
        raw = self._request("GET", self.res_base, f"{self.res_path}/users/{username}")
        return {
            "user_id": _first(raw, "user_id", "userId", "id", default=username),
            "username": _first(raw, "username", "user", default=username),
            "data_gb": _first(raw, "remaining_gb", "data_gb", "dataGb", "balance_gb"),
            "_raw": raw,
        }

    def add_residential_balance(self, user_id: str, data_gb: float) -> dict:
        """Top up a residential sub-user's data balance (the residential 'refresh')."""
        return self._request(
            "POST",
            self.res_base,
            f"{self.res_path}/users/add_balance",
            json={"user_id": user_id, "data_gb": data_gb},
        )

    # --------------------------------------------------------------- ISP (time)
    def create_isp_user(
        self,
        username: str,
        password: str,
        *,
        proxy_amount: int,
        country: str,
        product: str,
        pay_terms: str | None = None,
        auth_type: str | None = None,
    ) -> dict:
        """Provision an ISP sub-user. You supply username (10-15 chars) and
        password (exactly 10 chars); the API enforces those lengths."""
        body: dict = {
            "username": username,
            "password": password,
            "proxyAmount": proxy_amount,
            "country": country,
            "product": product,
        }
        if pay_terms:
            body["payTerms"] = pay_terms
        if auth_type:
            body["authType"] = auth_type
        raw = self._request("POST", self.isp_base, f"{self.isp_path}/users/create", json=body)
        return {
            "user_id": _first(raw, "user_id", "userId", "id", default=username),
            "username": username,
            "password": password,
            "_raw": raw,
        }

    def view_isp_user(self, user_id: str) -> dict:
        raw = self._request("GET", self.isp_base, f"{self.isp_path}/users/{user_id}")
        return {
            "user_id": _first(raw, "user_id", "userId", "id", default=user_id),
            "expires_at": _first(raw, "expires_at", "expiry", "expiration", "expiry_date"),
            "_raw": raw,
        }

    def extend_isp_user(self, user_id: str, pay_terms: str | None = None) -> dict:
        """Extend an ISP sub-user's expiry (the ISP 'refresh'/'refresh token').

        Default extension is 30 days; payTerms changes it to monthly/quarterly/etc.
        """
        params = {"payTerms": pay_terms} if pay_terms else None
        return self._request(
            "PATCH",
            self.isp_base,
            f"{self.isp_path}/users/extend/{user_id}",
            params=params,
        )

    def check_isp_stock(self) -> dict:
        return self._request("GET", self.isp_base, f"{self.isp_path}/users/check_stock")
