# Proxy Credential Lifecycle — Setup & Values to Confirm

This explains the proxy auto-provisioning and rotation system and the exact
values you need to fill in. Until you turn it on, **nothing changes** — the
scrapers keep using the static `TORCH_USERNAME` / `TORCH_PASSWORD` from `.env`.

## How it works (the short version)

Torch's reseller API (`proxiesapi.xyz`) is a **management API**. You authenticate
with one long-lived **reseller Bearer token** (`TORCH_API_KEY`). With it you
create "sub-users", and each sub-user is a proxy username+password you plug into
the gateway.

- **Get a proxy ("key")** → create a sub-user (`POST .../users/create`).
- **Refresh when it expires** →
  - ISP (time-based): `PATCH .../users/extend/{user_id}` ← this is the "refresh token" step.
  - Residential (data-based): `POST .../users/add_balance` (top up GB).
- If a sub-user can't be renewed → create a fresh one automatically.

The manager (`proxy/credential_manager.py`) keeps healthy credentials in Redis
and a Celery beat task (`refresh_proxy_credentials`, every 15 min) renews them
ahead of time.

Country rotation is handled by `proxy/proxy_builder.py`. You only store the base
sub-user credentials once. For every scrape the app builds the right proxy:

```text
US/CA -> nsstandard.x.proxiess.com:9000
SG/IN/VN/MY/CN -> nsstandardasia.x.proxiess.com:9002
DE/RU/FI -> nsstandardeu.x.proxiess.com:9001
```

The Standard residential dashboard exports `IP:PORT:USER:PASS` where country
targeting is appended to the password, for example:

```text
host:port:TORCH_USERNAME:TORCH_PASSWORD-country-us
```

So in `.env`, set `TORCH_PASSWORD` to the **base password only** without the
`-country-xx` suffix. The app appends the country/session suffix itself.

## To switch it on

1. Fill in the confirmed values below in `.env`.
2. Set `TORCH_AUTO_PROVISION=true`.
3. Restart the worker + beat.

## Values I need you to confirm  (each is a `# TODO(torch)` in the code)

| Setting | Current placeholder | What I need |
|---|---|---|
| `TORCH_API_KEY` | empty | Your reseller Bearer token from the Torch dashboard. |
| `TORCH_USERNAME` | `your_torch_username` | The dashboard sub-user from generated proxies. |
| `TORCH_PASSWORD` | `your_base_proxy_password` | The base password before any `-country-xx` suffix. |
| `TORCH_HOST_RESIDENTIAL` / `_PORT` | `nsstandard.x.proxiess.com:9000` | Default Standard gateway for US/CA. |
| `TORCH_RESIDENTIAL_GATEWAY_MAP` | prefilled | Country-to-gateway map for US, CA, SG, IN, VN, MY, CN, DE, RU, FI. |
| `TORCH_RESIDENTIAL_TARGETING_PLACEMENT` | `password` | Keep this for Standard. Set `username` only for legacy products that target in username. |
| `TORCH_RESELLER_BASE_RESIDENTIAL` | `https://standard.proxiesapi.xyz` | Confirm the reseller API host for Standard. Public docs show the API pattern but not every dashboard product. |
| `TORCH_RESIDENTIAL_PRODUCT` | `standard` | Confirm the API path segment for Standard. |
| `TORCH_RESELLER_BASE_ISP` | `https://isp.proxiesapi.xyz` | The reseller host for `tl-isps` (not shown in the public docs). |
| `TORCH_HOST_ISP` / `_PORT` | `isp.torchlabs.xyz:9999` | Same, for ISP. |
| `TORCH_ISP_PRODUCT_NAME` | empty | Exact ISP product name for your country (the `product` field on create). |
| `TORCH_ISP_PROXY_AMOUNT` | `1` | How many proxies per ISP sub-user. |

## Things the public docs didn't show (handled defensively, but worth a live test)

- The exact **request body** of the residential `create` endpoint (we send `{data_gb}`).
- The exact **response field names** (`user_id` / `password` / `data_gb` / `expires_at`).
  The client tries several likely spellings (see `_first()` in `proxy/torch_client.py`)
  so a small naming difference won't crash it — but please run one real create and
  paste me the JSON so I can pin the field names exactly.

## Manual test commands (sanity-check your token before flipping the switch)

```bash
# Create a residential sub-user (adjust host/product to your real ones):
curl --location --request POST 'https://premium.proxiesapi.xyz/proxy_api/v1/premium/users/create' \
  -H "Authorization: Bearer <YOUR_RESELLER_TOKEN>" \
  -H "Content-Type: application/json" \
  --data-raw '{"data_gb": 0.1}'

# Create an ISP sub-user:
curl --location --request POST 'https://isp.proxiesapi.xyz/proxy_api/v1/tl-isps/users/create' \
  -H "Authorization: Bearer <YOUR_RESELLER_TOKEN>" \
  -H "Content-Type: application/json" \
  --data-raw '{"username":"tbftest12345","password":"abcdef0123","proxyAmount":1,"country":"US","product":"<PRODUCT_NAME>","payTerms":"monthly","authType":"user"}'

# Extend (refresh) an ISP sub-user:
curl --location --request PATCH 'https://isp.proxiesapi.xyz/proxy_api/v1/tl-isps/users/extend/<USER_ID>?payTerms=monthly' \
  -H "Authorization: Bearer <YOUR_RESELLER_TOKEN>"
```

Paste me the JSON responses and I'll lock in any field-name differences.

## Runtime controls

Automatic renewal is scheduled every 15 minutes by Celery beat:

```text
workers.tasks.proxy_credentials.refresh_proxy_credentials
```

You can also force one provisioning/refresh pass after editing `.env`:

```bash
curl -X POST http://localhost:8000/api/v1/proxy/credentials/refresh \
  -H "X-API-Key: <SECRET_KEY>"
```

Check masked status:

```bash
curl http://localhost:8000/api/v1/proxy/credentials \
  -H "X-API-Key: <SECRET_KEY>"
```
