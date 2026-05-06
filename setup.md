# How I Built a Personal Swiggy Order Analytics Tool

*A story about reverse-engineering a food delivery app, fighting AWS firewalls, and learning more about my biryani habit than I probably needed to.*

---

## The Idea

It started with a simple question: **how much am I actually spending on Swiggy?**

I knew it was "a lot" — but I had no idea how much, on what, from where, or whether I was getting any real value from those discounts that flash green every time I checkout. I wanted real numbers. Charts. Patterns.

Swiggy has an in-app order history, but it's a scrollable list — no aggregation, no insights, no exports. So I decided to build my own.

The goal was simple: pull my order history into a database, run it through pandas, and generate some honest statistics about my food delivery habits.

---

## Project Structure

Before writing a single line, I thought about how to keep things clean. The project ended up with two clear responsibilities:

```
swiggy-order-analytics/
├── auth.py          ← handles Swiggy login and session
├── fetch.py         ← pulls orders from API, stores in SQLite
├── analyze.py       ← loads data, runs analysis, writes charts
├── analysis.md      ← generated report with observations
├── charts/          ← all generated chart images
├── .env             ← your session cookies (never committed)
├── .env.example     ← template showing what goes in .env
└── .gitignore       ← keeps swiggy.db and .env off git
```

The fetch step and the analysis step are intentionally separate. You fetch once, then iterate on analysis as many times as you want without hitting the API again. Clean separation of concerns.

---

## Step 1: Finding the API

Swiggy doesn't have a public API. But every time you open your order history on `swiggy.com`, your browser is calling *something*. So I opened Chrome DevTools, went to the Network tab, and watched what happened when I clicked "Orders".

There it was:

```
GET https://www.swiggy.com/dapi/order/all
```

A JSON response with a paginated list of orders — each one containing restaurant name, order total, timestamp, and a full breakdown of every item including prices, GST, discounts, and food categories.

Pagination works using the last `order_id` as a cursor:

```
GET https://www.swiggy.com/dapi/order/all?order_id=<last_id>
```

Each page returns 5 orders. To get all orders, you keep requesting the next page until you get an empty list back.

Simple enough. Or so I thought.

---

## Step 2: Authentication — More Complicated Than Expected

The orders endpoint requires you to be logged in. Swiggy uses an OTP-based login flow, and looking at the network requests, the sequence was:

1. **GET** `swiggy.com` → get a `csrfToken` from the page HTML and a `__SW` cookie from the response
2. **POST** `dapi/auth/sms-otp` with your mobile number, the CSRF token, and the `__SW` cookie in headers
3. **GET** `swiggy.com` again → Swiggy rotates the CSRF token after OTP send, so you need a fresh one
4. **POST** `dapi/auth/otp-verify` with the OTP and the new CSRF token
5. Done — the session now carries authenticated cookies

A few things that weren't obvious:

- The `__SW` cookie **must** be passed explicitly in the OTP send request headers, not just through the session. Without it, the request silently fails — Swiggy returns 200 but does nothing.
- The CSRF token is rotated between the OTP send and OTP verify steps. You have to fetch a fresh one in between, or verification fails.
- Swiggy returns HTTP 200 for error responses, so you can't rely on status codes alone. You have to inspect the JSON body for error codes.

I wrote `auth.py` with two clean functions: `request_otp(phone)` and `verify_otp(session, otp)`. The session object is passed between them, carrying the cookies through the entire flow.

---

## Hurdle 1: The AWS WAF

After writing the auth flow, I ran the script and hit an immediate wall:

```
RuntimeError: Could not find csrfToken in Swiggy homepage — page structure may have changed
```

Debugging showed the actual problem: the response body was **completely empty**. Status `202`. Zero bytes.

```
status: 202
length: 0
has csrfToken: False
cookies: []
```

Swiggy had deployed **AWS WAF (Web Application Firewall)** in front of their site. Any request that didn't come from a real browser was being intercepted and returned as a challenge — an empty 202 with this header:

```
x-amzn-waf-action: challenge
```

The WAF challenge requires JavaScript execution to solve, which a `requests.Session` simply cannot do. A real browser handles it invisibly; a Python script never gets past it.

The OTP login flow was dead.

---

## The Fix: Browser Cookies

The workaround was straightforward once I accepted that authentication had to happen in a real browser:

1. Log in to `swiggy.com` normally in Chrome
2. Open DevTools → Network tab → click any request to `/dapi/order/all`
3. In the Request Headers, find the `Cookie` header — copy the entire value

That cookie string contains everything: the session token, device ID, the `__SW` cookie, and crucially, the `aws-waf-token` that proves a real browser solved the WAF challenge.

```
SWIGGY_COOKIE=__SW=...; _session_tid=...; aws-waf-token=...
```

This goes into a `.env` file that is **gitignored** and never committed. The script reads it at runtime. Treat it like a password — it's essentially a temporary login credential for your Swiggy account.

With the cookie injected into the `requests.Session`, every API call went through without issues.

---

## Hurdle 2: The Pagination Limit

With authentication solved, I ran the fetch and got:

```
Total orders on account: 999
Fetched 45 / 999
Downloaded 45 orders (including non-delivered).
```

Wait. 999 orders, but only 45 fetched?

I wrote a diagnostic to manually step through the pages:

```
Page 1:  5 orders
Page 2:  5 orders
...
Page 9:  5 orders
Page 10: 0 orders  ← stops here
```

The API hard-stops at 45 orders regardless of what `total_orders: 999` says. That 999 is almost certainly a display cap — Swiggy's way of showing "999+" without revealing the actual count.

The web API simply doesn't expose your full order history. This is a deliberate server-side limit, not a bug in the pagination logic. After page 9, the cursor returns an empty list and there's no way around it through the web endpoint.

**What this means for the analysis:** everything here is based on your most recent ~44 delivered orders. Older orders are inaccessible through this approach. The patterns are real but the window is narrow.

---

## The Database

With the data in hand, I stored it in a local SQLite database with two tables:

**`orders`** — one row per delivered order:
```
order_id, order_total, restaurant_name, order_time,
order_status, rain_mode, on_time
```

**`order_items`** — one row per item in each order:
```
order_id, item_name, is_veg, quantity, base_price,
final_price, subtotal, total, effective_item_price,
item_total_discount, packing_charges, gst,
service_charges, service_tax, category, veg_classifier
```

A few design decisions worth noting:

- Only **Delivered** orders are saved. Cancelled or failed orders are downloaded but discarded.
- `INSERT OR IGNORE` on orders + per-order `rowcount` check means re-running the script never duplicates data.
- Items are only inserted when the parent order is new — if an order already exists, its items are skipped entirely. This avoids the subtle bug where a cumulative insert counter would let old orders' items get re-attempted on subsequent runs.

---

## The Analysis Stack

With `swiggy.db` ready, the analysis runs entirely from `analyze.py`:

```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
```

The script loads both tables into DataFrames, runs 13 analyses, saves charts to `charts/`, and writes a full `analysis.md` report — all in one shot. No manual steps.

Everything follows the same pattern:
1. Compute the metric from the DataFrame
2. Write the observation and interpretation to the markdown
3. Generate and save the chart
4. Flag anything statistically suspect

---

## What We Captured (and What We Missed)

**What's in the data:**
- Order totals, timestamps, restaurant names
- Every item with full price breakdown (base, final, discount, GST, packing)
- Food category from Swiggy's catalog
- Veg / Non-veg / Egg classifier per item
- Rain mode and on-time delivery flags per order

**What's not in the data:**
- **Order-level coupons** — codes like `SWIGGYIT` applied at checkout don't show up in `item_total_discount`. Actual savings are likely higher than what we captured.
- **Delivery fees** — charged at the order level, not reflected in item-level data. The gap between `order_total` and sum of item totals is partly explained by this.
- **Historical orders** — anything older than the most recent ~45 orders is inaccessible.
- **Ratings and reviews** — not in the order history API response.

---

## Lessons Learned

**On reverse-engineering APIs:**
Unofficial APIs are fragile by nature. The endpoint, the required cookies, the CSRF rotation behaviour, or the WAF rules can change at any time without notice. This tool works as of the time it was built — it may need updating if Swiggy changes their auth flow.

**On small samples:**
44 orders sounds like a lot until you start slicing it by day of week, restaurant, and food category. Suddenly you have bars with 1–2 data points and the temptation to over-interpret is real. Every chart in the analysis includes a flag for this. Descriptive statistics on small samples describe *what happened*, not *what you tend to do*.

**On cookies and security:**
Session cookies are login credentials. The `.env` file that holds them is gitignored, never logged, never printed. If you're building something similar: treat cookies like passwords, because that's exactly what they are.

---

## Running It Yourself

```bash
# 1. Clone and enter the project
cd swiggy-order-analytics

# 2. Log in to swiggy.com in Chrome, copy the Cookie header
#    from any /dapi/order/all request in DevTools → Network
cp .env.example .env
# paste your cookie string into .env

# 3. Fetch your orders
python3 fetch.py
# → creates swiggy.db

# 4. Run the analysis
python3 analyze.py
# → writes analysis.md and charts/
```

Dependencies: `requests`, `pandas`, `matplotlib`, `seaborn`, `numpy`

---

*Built for curiosity. The biryani habit has been confirmed, documented, and charted.*
