"""Best-effort proxy exit-IP capture.

Makes a tiny request through a proxy URL to an IP-echo service to learn the exit
IP. Used to record which IP each crawl egressed from (per-attempt stats).

Notes:
- For sticky / ISP sessions the proxy URL carries a session id, so the echo
  reuses the same exit IP — the captured IP is exact.
- For rotating residential there is no session, so the echo may land on a
  different pool IP than the actual page fetch — treat it as a representative IP.
- Never raises: any failure returns None so it can't break a scrape.
"""

import logging

import httpx

from api.config import settings

logger = logging.getLogger(__name__)


async def get_exit_ip(proxy_url: str | None) -> str | None:
    if not proxy_url or not settings.capture_exit_ip:
        return None
    try:
        async with httpx.AsyncClient(proxy=proxy_url, timeout=settings.exit_ip_timeout) as client:
            resp = await client.get(settings.exit_ip_echo_url)
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    ip = data.get("ip") or data.get("origin")
                except ValueError:
                    ip = resp.text.strip() or None
                return ip[:64] if ip else None
    except Exception:
        logger.debug("Exit IP capture failed", exc_info=True)
    return None
