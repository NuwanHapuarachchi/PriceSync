"""Credit-careful end-to-end proxy self-test.

What it proves, cheaply:
  1. Your reseller token works and a residential sub-user can be provisioned
     ("get a proxy key").
  2. Traffic actually routes through the proxy — by comparing your direct public IP
     against the IP seen when going through the proxy. This uses only a few KB.
  3. (optional) One real competitor page fetch, if you pass --target URL.

It also prints the RAW create response so we can pin down the exact field names.

Run it INSIDE the worker container (it has the deps installed):

    docker compose exec worker python scripts/test_proxy.py
    docker compose exec worker python scripts/test_proxy.py --target https://www.newegg.com/p/N82E16819113567

Credit safety:
  * Provisions only TORCH_RESIDENTIAL_ALLOC_GB (default 0.5 GB) — allocation, not spend.
  * The IP check is a single tiny request (~1 KB).
  * Skip provisioning entirely with --static to test a hand-made sub-user instead.
"""

from __future__ import annotations

import argparse
import sys

import httpx

from api.config import settings
from proxy.proxy_builder import build_rotating_proxy

IP_ECHO_URL = "https://api.ipify.org?format=json"


def _mask(s: str) -> str:
    if not s:
        return "(empty)"
    return s[:4] + "***" if len(s) > 4 else "***"


def _public_ip(proxy_url: str | None) -> str:
    kwargs = {"timeout": 30}
    if proxy_url:
        kwargs["proxy"] = proxy_url
    with httpx.Client(**kwargs) as client:
        r = client.get(IP_ECHO_URL)
        r.raise_for_status()
        return r.json().get("ip", "?")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", help="optional real URL to fetch through the proxy")
    parser.add_argument("--static", action="store_true",
                        help="use TORCH_USERNAME/PASSWORD instead of provisioning")
    parser.add_argument("--geo", default=settings.torch_isp_country, help="country code, e.g. US")
    args = parser.parse_args()

    print("=" * 60)
    print("PriceSync proxy self-test")
    print("=" * 60)
    print(f"auto_provision : {settings.torch_auto_provision}")
    print(f"api_key set    : {bool(settings.torch_api_key)}")
    print(f"resi gateway   : {settings.torch_host_residential}:{settings.torch_port_residential}")
    print(f"reseller base  : {settings.torch_reseller_base_residential}/proxy_api/v1/{settings.torch_residential_product}")
    print()

    # --- 1. Obtain credentials -------------------------------------------------
    if args.static or not settings.torch_api_key:
        if not settings.torch_username or not settings.torch_password:
            print("ERROR: no TORCH_API_KEY (to provision) and no static "
                  "TORCH_USERNAME/TORCH_PASSWORD to fall back on.")
            print("Set one of them in .env and retry.")
            return 2
        username, password = settings.torch_username, settings.torch_password
        print(f"[1] Using STATIC credentials: user={_mask(username)}")
    else:
        from proxy.torch_client import TorchAPIError, TorchClient
        client = TorchClient()
        print(f"[1] Provisioning a residential sub-user "
              f"({settings.torch_residential_alloc_gb} GB)...")
        try:
            res = client.create_residential_user(data_gb=settings.torch_residential_alloc_gb)
        except TorchAPIError as exc:
            print(f"    FAILED to provision: {exc}")
            print("    -> Check TORCH_API_KEY, TORCH_RESELLER_BASE_RESIDENTIAL, "
                  "and TORCH_RESIDENTIAL_PRODUCT in .env.")
            return 2
        print("    RAW create response (paste this to me to pin field names):")
        print("    " + repr(res.get("_raw")))
        username = res.get("username")
        password = res.get("password")
        print(f"    user_id={res.get('user_id')}  user={_mask(str(username))}  "
              f"data_gb={res.get('data_gb')}")
        if not username or not password:
            print("    ERROR: response did not contain username/password — "
                  "the field names differ. Send me the RAW response above.")
            return 2

    # --- 2. Build the proxy and prove routing ---------------------------------
    proxy_cfg = build_rotating_proxy(username, password, country=args.geo)
    print()
    print(f"[2] Proxy username sent to gateway : {proxy_cfg.username}")
    print(f"    Proxy URL (masked)             : http://{_mask(proxy_cfg.username)}:***@{proxy_cfg.server}")
    print()

    try:
        direct_ip = _public_ip(None)
        print(f"[3] Your DIRECT public IP   : {direct_ip}")
    except Exception as exc:
        direct_ip = None
        print(f"[3] Could not get direct IP: {exc}")

    try:
        proxied_ip = _public_ip(proxy_cfg.url)
        print(f"[4] IP THROUGH the proxy    : {proxied_ip}")
    except Exception as exc:
        print(f"[4] PROXY REQUEST FAILED: {exc}")
        print("    -> Common causes: wrong gateway host/port, HTTP 407 = bad "
              "username format or expired sub-user.")
        return 2

    print()
    if direct_ip and proxied_ip and direct_ip != proxied_ip:
        print("RESULT: ✅ SUCCESS — traffic is routing through the proxy "
              "(egress IP changed).")
    elif proxied_ip:
        print("RESULT: ⚠️  Proxy responded but the IP did not change. "
              "Could be a transparent proxy or a config issue — tell me both IPs.")

    # --- 5. Optional real target ----------------------------------------------
    if args.target:
        print()
        print(f"[5] Fetching real target through proxy: {args.target}")
        try:
            with httpx.Client(proxy=proxy_cfg.url, timeout=40,
                              headers={"User-Agent": "Mozilla/5.0"}) as client:
                r = client.get(args.target)
            print(f"    HTTP {r.status_code}, {len(r.content)} bytes "
                  f"(first 120 chars): {r.text[:120]!r}")
        except Exception as exc:
            print(f"    target fetch failed: {exc}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
