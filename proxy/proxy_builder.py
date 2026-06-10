import secrets
from urllib.parse import quote

from api.config import settings


def _new_session_id() -> str:
    return secrets.token_hex(4)


def build_rotating_proxy(username: str, password: str, country: str | None = None) -> str:
    safe_pw = quote(password, safe="")
    host = settings.torch_host_residential
    port = settings.torch_port_residential
    if country:
        cred = f"{username}:{safe_pw}:country-{country.upper()}"
    else:
        cred = f"{username}:{safe_pw}"
    return f"http://{cred}@{host}:{port}"


def build_sticky_proxy(
    username: str,
    password: str,
    country: str | None = None,
    session_id: str | None = None,
) -> tuple[str, str]:
    sid = session_id or _new_session_id()
    safe_pw = quote(password, safe="")
    parts = [f"{username}:{safe_pw}"]
    if country:
        parts.append(f"country-{country.upper()}")
    parts.append(f"session-{sid}")
    cred = ":".join(parts)
    host = settings.torch_host_residential
    port = settings.torch_port_residential
    return f"http://{cred}@{host}:{port}", sid


def build_isp_proxy(username: str, password: str) -> str:
    safe_pw = quote(password, safe="")
    return f"http://{username}:{safe_pw}@{settings.torch_host_isp}:{settings.torch_port_isp}"
