# How PriceSync's Proxies Work

A plain-language walkthrough of how the scraper uses Torch proxies — how
residential IPs rotate, how sticky sessions work, and how/when the system
switches from rotating residential to ISP/sticky mode.

> Code references: `proxy/proxy_builder.py`, `proxy/router.py`,
> `proxy/session_manager.py`, `scrapers/dispatcher.py`.

---

## 1. Why proxies at all?

When our server visits a competitor's product page directly, the site sees a
**datacenter IP** (our AWS box) making lots of requests and blocks it. A **proxy**
relays our request through a *different* IP that looks like an ordinary shopper,
so the site responds normally. We rent these IPs from **Torch**.

We use (or plan to use) two kinds:

| Type | What it is | Best for |
|---|---|---|
| **Residential (rotating)** | A pool of real home-ISP IPs; each request can get a *different* IP | High-volume, low-trust reads — most product pages |
| **ISP / sticky** | A stable, ISP-grade IP held for a whole session | High-trust flows and sites that CAPTCHA rotating IPs |

---

## 2. The proxy "address" we build

For every request we construct a proxy URL like:

```
http://<username>:<password>@<gateway-host>:<port>
```

- **username / password** — your Torch credentials (`TORCH_USERNAME` / `TORCH_PASSWORD`).
- **gateway-host:port** — Torch's entry point. For residential it's a regional
  Standard gateway (e.g. `nsstandard.x.proxiess.com:9000` for US; Asia/EU have
  their own hosts — see `torch_residential_gateway_map`).
- **targeting** — which country (and whether to "stick") is encoded by appending
  to the **password**, the format Torch Standard uses, e.g.
  `password-country-us` (and `_session-ab12` for sticky). This is in
  `_build_password()` in `proxy/proxy_builder.py`.

So the country and session aren't separate fields — they're baked into the
credentials string the gateway reads.

---

## 3. Residential **rotation** — how a fresh IP happens

`build_rotating_proxy(username, password, country)` builds a proxy string with a
country but **no session id**:

```
user : pass-country-us @ nsstandard.x.proxiess.com:9000
```

Because there's **no session id**, Torch's gateway gives each new connection a
**different residential IP** from its pool. We don't pick the IP or call a
"rotate" endpoint — rotation is automatic: *new request → new exit IP*. This is
what Tier 1 (curl) and the default browser path use.

Think of it as: "give me *any* US home IP" — and you get a new stranger each time.

---

## 4. **Sticky** sessions — how an IP is held

Some flows need the *same* IP across several requests (e.g. add-to-cart →
shipping, or to look like one consistent shopper). `build_sticky_proxy(...)` adds
a **session id** to the password:

```
user : pass-country-us_session-ab12 @ nsstandard.x.proxiess.com:9000
```

As long as we send the **same session id**, Torch routes us through the **same
exit IP**. We manage these session ids in Redis via `SessionManager`
(`proxy/session_manager.py`):

- **get_or_create(domain, geo)** — reuse the existing session for that
  domain+country, or mint a new one.
- A session is retired automatically after **50 requests** or **60 minutes**
  (`SESSION_MAX_REQUESTS` / `SESSION_MAX_AGE_MIN`), so a single IP isn't
  overused.
- **retire(domain, geo)** — drop the session immediately when we detect a block,
  so the next request gets a fresh IP instead of reusing a burned one.

Redis is used so the session is shared across all worker processes (otherwise two
workers would each pick a different IP and "sticky" would mean nothing).

---

## 5. The 3 tiers and which proxy they use

For each URL the dispatcher (`scrapers/dispatcher.py`) tries escalating methods.
The proxy each uses:

| Tier | Tool | Proxy used |
|---|---|---|
| **1** | curl (fast) | Residential **rotating** |
| **2** | Playwright (real browser) | Residential **rotating**, or **sticky** if the router chose `isp_sticky` |
| **3** | Camoufox (stealth browser) | Residential **sticky** |

If a tier fails (block, CAPTCHA, timeout, error), the dispatcher escalates to the
next tier. A working tier returns immediately.

---

## 6. How the **residential → ISP / sticky switch** is decided

Before scraping, `proxy/router.py` computes a **risk score** (0–1) for the request
— either from the ML model, or, if the model isn't trained yet, from a rule-based
fallback (recent block rate for that domain, bumped up if recent CAPTCHAs / 403s).
That score maps to an **action** and a **proxy type**:

| Risk score | Action | Proxy type |
|---|---|---|
| < 0.25 | `proceed` | residential rotating |
| < 0.50 | `rotate` | residential rotating (force a fresh IP) |
| < 0.70 | `switch_isp` | **isp_sticky** |
| < 0.85 | `slow_down` | **isp_sticky** |
| ≥ 0.95 | `abort` | none (skip — too risky) |

So as a domain blocks us more, the score climbs and the system **escalates from
rotating residential → sticky** (and at the extreme, aborts to avoid wasting
proxy credits). The dispatcher reads `proxy_type`; if it's `isp_sticky` it turns
on `use_sticky`, so Tier 2/3 hold a session instead of rotating.

> **Important current limitation:** when the router says `isp_sticky`, the code
> today still routes through the **residential** gateway with a sticky session —
> it does **not yet** use a dedicated **ISP** gateway. `build_isp_proxy()` exists
> but isn't wired in, and the ISP gateway host isn't configured. Properly routing
> `isp_sticky` through real ISP proxies (which resist CAPTCHA far better than
> rotating residential) is a pending fix. Until then, "switch to ISP" effectively
> means "switch to a sticky residential session."

---

## 7. End-to-end, for one crawl

```
1. Router scores the request          → e.g. risk 0.8 → action "slow_down", isp_sticky
2. Dispatcher turns on use_sticky
3. Tier 1 (rotating residential) tries first (fast)
      ↳ success? return.  blocked? escalate.
4. Tier 2 (browser) tries, with a sticky session if isp_sticky
      ↳ success? return.  blocked? escalate.
5. Tier 3 (Camoufox stealth, sticky) — last resort
6. On a block at any sticky tier, the session is retired so the next try
   gets a fresh IP.
7. Every attempt is logged (domain, proxy type, geo, session, tier, status)
   — this feeds both the dashboard and the ML risk model.
```

That logged history is what lets the risk score get smarter over time: domains
that block a lot get higher scores, so future requests start "more carefully"
(sticky / slower) instead of burning rotating IPs on a site that always blocks.
