# swiggy-order-analytics

Pulls your personal Swiggy order history into a local SQLite database and runs statistical analysis on it — spending patterns, restaurant habits, discount effectiveness, veg/non-veg splits, packing charge outliers, and more.

---

## Project structure

```
swiggy-order-analytics/
├── auth.py          # Swiggy OTP login flow (blocked by WAF — see below)
├── fetch.py         # Fetches orders from Swiggy API, stores in SQLite
├── analyze.py       # Loads data, runs analysis, generates charts
├── .env             # Your session cookies — never committed
├── .env.example     # Template showing what goes in .env
└── .gitignore
```

---

## Setup

**Dependencies**

```bash
pip3 install requests pandas matplotlib seaborn numpy
```

**Get your session cookie**

Swiggy doesn't have a public API, but the web app calls `GET /dapi/order/all` internally. The endpoint is protected by AWS WAF, which blocks non-browser requests — so scripted OTP login doesn't work. The workaround:

1. Log in to `swiggy.com` in Chrome
2. Open DevTools → Network tab → click any request to `/dapi/order/all`
3. In Request Headers, find the `Cookie` header and copy the entire value
4. Paste it into `.env`:

```bash
cp .env.example .env
# open .env and paste your cookie string after SWIGGY_COOKIE=
```

The cookie includes `aws-waf-token` (the WAF challenge solution your browser solved), `_session_tid`, and `__SW`. Treat it like a password — it expires when you log out or Swiggy rotates sessions.

**Fetch orders**

```bash
python3 fetch.py
```

Creates `swiggy.db` with two tables: `orders` and `order_items`. Re-running is safe — duplicate orders are skipped via `INSERT OR IGNORE`.

**Run analysis**

```bash
python3 analyze.py
```

Generates `analysis.md` and saves charts to `charts/`.

---

## Hurdles

**AWS WAF**
Any request without a valid `aws-waf-token` gets a silent HTTP 202 with an empty body. The WAF challenge requires JavaScript execution, which a Python `requests.Session` can't do. Solution: extract the full cookie string from a real browser session after manual login.

**Pagination limit**
The API reports `total_orders: 999` but hard-stops at 45 orders (9 pages × 5 per page). The cursor-based pagination (`?order_id=<last_id>`) returns an empty list after page 9 regardless of account history. This is a server-side limit — there's no workaround through the web endpoint. All analysis is based on the most recent ~44 delivered orders.

**CSRF token rotation**
`auth.py` implements the full OTP flow for reference: Swiggy rotates the CSRF token after the OTP send step, requiring a second `GET swiggy.com` before the verify call. The `__SW` cookie must also be passed explicitly in the OTP send headers. Despite all this, the AWS WAF makes this flow non-functional for scripted use.

**Mobile app API — considered, not pursued**
The Swiggy mobile app likely calls a different internal API that may not have the same 45-order cap. In theory, routing phone traffic through an HTTPS proxy (mitmproxy, Charles, Proxyman) would let you observe those requests and compare pagination models. We chose not to go down that path — intercepting app traffic starts touching areas the app wasn't designed to expose, and for a personal analytics project that felt like the wrong trade-off. The web endpoint, used from your own browser session with your own cookies, is a reasonable boundary to stay within.

---

## Data captured

Each delivered order stores: order total, restaurant name, timestamp, rain mode, on-time flag, and a full item breakdown including base price, final price, discount, GST, packing charges, service charges, food category, and veg/non-veg classifier.

Not captured: order-level coupon codes, delivery fees, orders older than the most recent ~45.

---

## Notes

- `.env` is gitignored — never commit your session cookies
- `swiggy.db` is gitignored — contains your personal order data
- `charts/` and `analysis.md` are gitignored — generated at runtime from your local data
