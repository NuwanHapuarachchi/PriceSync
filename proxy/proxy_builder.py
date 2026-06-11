"""Proxy URL builder for Torch Labs residential/ISP gateways.

Fixes SCR-4/SS-3b: geo/session params are now encoded in the USERNAME
(dash-separated format: USER-country-US-session-ab12) not after the password.
Returns structured proxy dicts for Playwright/Camoufox compatibility (SCR-3/SS-3a).
"""

import secrets
from urllib.parse import quote

from api.config import settings


def _new_session_id() -> str:
    return secrets.token_hex(4)


def _build_username(username: str, country: str | None = None, session_id: str | None = None) -> str:
    """Build Torch Labs username with optional geo/session targeting.

    Torch format: USERNAME-country-US-session-XXXX (dash-separated in username).
    """
    parts = [username]
    if country:
        parts.append(f"country-{country.upper()}")
    if session_id:
        parts.append(f"session-{session_id}")
    return "-".join(parts)


class ProxyConfig:
    """Structured proxy configuration for multi-tier scraper compatibility."""

    def __init__(self, server: str, username: str, password: str):
        self.server = server
        self.username = username
        self.password = password

    @property
    def url(self) -> str:
        """Full proxy URL for curl_cffi and similar HTTP clients."""
        safe_user = quote(self.username, safe="")
        safe_pw = quote(self.password, safe="")
        return f"http://{safe_user}:{safe_pw}@{self.server}"

    @property
    def playwright_dict(self) -> dict:
        """Proxy dict for Playwright — uses separate server/username/password fields."""
        return {
            "server": f"http://{self.server}",
            "username": self.username,
            "password": self.password,
        }

    def __str__(self) -> str:
        return self.url

    def __bool__(self) -> bool:
        return bool(self.username)


def build_rotating_proxy(
    username: str, password: str, country: str | None = None
) -> ProxyConfig:
    """Build a rotating residential proxy config."""
    host = settings.torch_host_residential
    port = settings.torch_port_residential
    user = _build_username(username, country=country)
    return ProxyConfig(server=f"{host}:{port}", username=user, password=password)


def build_sticky_proxy(
    username: str,
    password: str,
    country: str | None = None,
    session_id: str | None = None,
) -> tuple[ProxyConfig, str]:
    """Build a sticky session residential proxy config.

    Returns (ProxyConfig, session_id).
    """
    sid = session_id or _new_session_id()
    host = settings.torch_host_residential
    port = settings.torch_port_residential
    user = _build_username(username, country=country, session_id=sid)
    return ProxyConfig(server=f"{host}:{port}", username=user, password=password), sid


def build_isp_proxy(username: str, password: str) -> ProxyConfig:
    """Build an ISP proxy config."""
    return ProxyConfig(
        server=f"{settings.torch_host_isp}:{settings.torch_port_isp}",
        username=username,
        password=password,
    )
