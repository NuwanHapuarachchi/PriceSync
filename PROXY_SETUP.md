# Proxy Credential Lifecycle — Setup & Values to Confirm

This explains the new proxy auto-provisioning system and the exact values you need
to fill in. Until you turn it on, **nothing changes** — the scrapers keep using the
static `TORCH_USERNAME` / `TORCH_PASSWORD` from `.env`.

## How it works (the short version)

Torch's reseller API (`proxiesapi.xyz`) is a **management API**. You authenticate
with one long-lived **reseller Bearer token** (`TORCH_API_KEY`). With it you create
"sub-users", and each sub-user is a proxy username+password you plug into the gateway.

- **Get a proxy ("key")** → create a sub-user (`POST .../users/create`).
- **Refresh when it expires** →
  - ISP (time-based): `PATCH .../users/extend/{user_id}` ← this is the "refresh token" step.
  - Residential (data-based): `POST .../users/add_balance` (top up GB).
- If a sub-user can't be renewed → create a fresh one automatically.

The manager (`proxy/credential_manager.py`) keeps healthy credentials in Redis and a
Celery beat task (`refresh_proxy_credentials`, every 15 min) renews them ahead of time.

## To switch it on

1. Fill in the confirmed values below in `.env`.
2. Set `TORCH_AUTO_PROVISION=true`.
3. Restart the worker + beat.

## Values I need you to confirm  (each is a `# TODO(torch)` in the code)

| Setting | Current placeholder | What I need |
|---|---|---|
| `TORCH_API_KEY` | empty | Your reseller Bearer token from the Torch dashboard. |
| `TORCH_RESELLER_BASE_RESIDENTIAL` | `https://premium.proxiesapi.xyz` | The reseller host for the residential product you bought (could be `premium`, `smart`, `elite`, `iproyal`…). |
| `TORCH_RESIDENTIAL_PRODUCT` | `premium` | The path segment for that product (matches the host above). |
| `TORCH_RESELLER_BASE_ISP` | `https://isp.proxiesapi.xyz` | The reseller host for `tl-isps` (not shown in the public docs). |
| `TORCH_HOST_RESIDENTIAL` / `_PORT` | `resi.torchlabs.xyz:8888` | The **gateway** host:port you actually connect through (from the dashboard's "connection details"). |
| `TORCH_HOST_ISP` / `_PORT` | `isp.torchlabs.xyz:9999` | Same, for ISP. |
| `TORCH_ISP_PRODUCT_NAME` | empty | Exact ISP product name for your country (the `product` field on create). |
| `TORCH_ISP_PROXY_AMOUNT` | `1` | How many proxies per ISP sub-user. |
| Gateway username format | `USER-country-US-session-XXXX` | Confirm Torch's targeting format — is geo/session in the username with `-` like this? (Already implemented this way in `proxy/proxy_builder.py`; just needs a real-request sanity check.) |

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
