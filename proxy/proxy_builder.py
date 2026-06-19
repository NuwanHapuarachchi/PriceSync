"""Proxy URL builder for Torch residential/ISP gateways.

Torch Standard residential exports proxies as IP:PORT:USER:PASS and appends
targeting to the password, e.g. PASS-country-us. Older products may append
targeting to the username, so the placement remains configurable.
"""

import secrets
from urllib.parse import quote

from api.config import settings


def _new_session_id() -> str:
    return secrets.token_hex(4)


def _residential_gateway(country: str | None = None) -> str:
    """Return host:port for the requested residential country."""
    default = f"{settings.torch_host_residential}:{settings.torch_port_residential}"
    if not country:
        return default

    requested = country.upper()
    for item in (settings.torch_residential_gateway_map or "").split(","):
        if not item.strip() or "=" not in item:
            continue
        code, gateway = item.split("=", 1)
        if code.strip().upper() == requested and gateway.strip():
            return gateway.strip()
    return default


def _build_username(username: str, country: str | None = None, session_id: str | None = None) -> str:
    """Build legacy username-side targeting: USER-country-US-session-XXXX."""
    parts = [username]
    if country:
        parts.append(f"country-{country.upper()}")
    if session_id:
        parts.append(f"session-{session_id}")
    return "-".join(parts)


def _build_password(password: str, country: str | None = None, session_id: str | None = None) -> str:
    """Build Standard residential password-side targeting.

    Dashboard examples use lower-case countries: PASS-country-us.
    Sticky sessions are appended with `_session-...`, matching the provider
    convention used by Torch-style residential gateways.
    """
    value = password
    if country:
        value += f"-country-{country.lower()}"
    if session_id:
        value += f"_session-{session_id}"
    return value


def _build_residential_auth(
    username: str,
    password: str,
    country: str | None = None,
    session_id: str | None = None,
) -> tuple[str, str]:
    placement = (settings.torch_residential_targeting_placement or "password").lower()
    if placement == "username":
        return _build_username(username, country=country, session_id=session_id), password
    return username, _build_password(password, country=country, session_id=session_id)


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
    user, pw = _build_residential_auth(username, password, country=country)
    return ProxyConfig(server=_residential_gateway(country), username=user, password=pw)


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
    user, pw = _build_residential_auth(
        username, password, country=country, session_id=sid
    )
    return ProxyConfig(server=_residential_gateway(country), username=user, password=pw), sid


def isp_gateway_configured() -> bool:
    """True when a real ISP gateway host:port is set.

    Until the ISP gateway is plugged in (TORCH_HOST_ISP / TORCH_PORT_ISP), the
    sticky path falls back to a residential sticky session instead.
    """
    return bool(settings.torch_host_isp) and int(settings.torch_port_isp or 0) > 0


def build_isp_proxy(
    username: str,
    password: str,
    country: str | None = None,
    session_id: str | None = None,
) -> ProxyConfig:
    """Build an ISP proxy config against the dedicated ISP gateway.

    Geo/session targeting is applied the same way as residential by default
    (password-side). The exact ISP targeting format isn't documented publicly —
    once the real ISP gateway is known, confirm the format and adjust
    `torch_residential_targeting_placement` if ISP differs.  # TODO(torch)
    """
    user, pw = _build_residential_auth(
        username, password, country=country, session_id=session_id
    )
    return ProxyConfig(
        server=f"{settings.torch_host_isp}:{settings.torch_port_isp}",
        username=user,
        password=pw,
    )
