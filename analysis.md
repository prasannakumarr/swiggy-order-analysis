# Swiggy Order Analysis

**Dataset:** 44 delivered orders · 102 items
**Period:** 09 May 2025 → 25 Apr 2026
**Generated:** 2026-05-06 10:32

> ⚠️ **Statistical caveat:** n=44 is a small sample.
> All observations are descriptive only — patterns here reflect recent
> ordering history, not long-term behaviour. Treat percentages and rankings
> as indicative, not conclusive.

---

## 1. Spending Summary

| Metric | Value |
| --- | --- |
| n (orders) | 44 |
| Total Spent (₹) | 21237.00 |
| Mean (₹) | 482.66 |
| Median (₹) | 430.00 |
| Std Dev (₹) | 182.53 |
| IQR (₹) | 263.00 |
| Min (₹) | 189.00 |
| Max (₹) | 1086.00 |
| Q1 (₹) | 336.00 |
| Q3 (₹) | 599.00 |
| Skewness | 1.125 |
| Excess Kurtosis | 1.473 |

**Observation:** Mean (₹483) exceeds median (₹430) — the distribution is right-skewed (skewness = 1.13), pulled upward by a few large orders.
The IQR (₹263) captures the middle 50% of orders, ranging from ₹336 to ₹599.

**Interpretation:** Total spend of ₹21237 across 44 orders.
A high standard deviation (₹183) relative to the mean signals meaningful
variability — not every order is the same size, and occasional splurges are visible.

⚠️ Mean and median diverge by ₹53 — report median as the typical order value, not mean.
⚠️ n=44 — a single high-value outlier order shifts both mean and std dev noticeably.

![](charts/01_spending_summary.png)

---

## 2. Veg vs Non-Veg Breakdown

| Category | Count | Percentage (%) |
| --- | --- | --- |
| VEG | 63 | 61.8 |
| NONVEG | 38 | 37.3 |
| EGG | 1 | 1.0 |

*Additionally: 27 of 44 orders (61%) contained at least one non-veg item.*

**Observation:** VEG is the dominant category at 61.8% of all items ordered.
27 orders (61%) included at least one non-veg item.

**Interpretation:** A veg-forward ordering pattern is consistent across the history. Non-veg items appear occasionally but are not the primary choice.

⚠️ This counts **item rows**, not orders. An order with 3 veg items and 1 non-veg
contributes 3 to VEG — inflating the veg share without reflecting intent.
Always cross-reference with the order-level count above.

![](charts/02_veg_nonveg.png)

---

## 3. Top Restaurants

| Restaurant | Orders | Total Spend (₹) | Avg Order (₹) |
| --- | --- | --- | --- |
| Nandhana Palace | 7 | 3201.0 | 457.29 |
| Ambur Star Briyani | 5 | 2087.0 | 417.4 |
| Thalassery Restaurant | 5 | 2433.0 | 486.6 |
| Bombaysthan | 3 | 1130.0 | 376.67 |
| KOMBOZZ by Thalappakatti | 3 | 2240.0 | 746.67 |
| The Good Bowl | 3 | 1836.0 | 612.0 |
| Mani's Dum Biryani | 2 | 966.0 | 483.0 |
| Dindigul Thalappakatti - Since 1957
 | 2 | 1191.0 | 595.5 |
| Id - Chennai's Everyday Soulful | 2 | 1367.0 | 683.5 |
| Geetham Veg restaurant | 2 | 558.0 | 279.0 |
| Zaitoon | 2 | 1082.0 | 541.0 |
| Sizzling Curries The Kulambu Kadai | 2 | 717.0 | 358.5 |
| Chai Galli | 1 | 338.0 | 338.0 |
| Geetham Sweets, Savouries and Chaats | 1 | 317.0 | 317.0 |
| ITC Aashirvaad Soul Creations | 1 | 758.0 | 758.0 |
| ITC Master Chef Creations | 1 | 413.0 | 413.0 |
| Pizza Hut | 1 | 330.0 | 330.0 |
| Vaishno Thali | 1 | 273.0 | 273.0 |

**Observation:** 'Nandhana Palace' leads by order frequency. 'Nandhana Palace' accounts for the
highest cumulative spend. 12 of 18 restaurants were ordered
from more than once.

**Interpretation:** Repeat orders signal habit or strong preference.
A restaurant with high total spend but few orders suggests premium pricing —
worth checking if value matches cost. Restaurants ordered only once may have
been one-off explorations.

⚠️ With 44 orders across 18 restaurants, most appear only once.
"Top restaurant" here is a weak signal — even 2 orders is statistically marginal.
Rankings will stabilise with a larger order history.

![](charts/03_top_restaurants.png)

---

## 4. Order Time Patterns

**Orders by meal period:**

| Meal Period | Orders |
| --- | --- |
| Breakfast (6–10) | 0 |
| Lunch (11–14) | 11 |
| Snacks (15–17) | 4 |
| Dinner (18–22) | 29 |
| Late Night (23–5) | 0 |

**Observation:** Peak ordering hour is 20:00, peak day is Sunday,
and Breakfast (6–10) is the dominant meal period with 0 orders.

**Interpretation:** Orders cluster around Breakfast (6–10) — suggesting this is the primary use case for Swiggy in this dataset.
The day-of-week pattern can reveal whether delivery is a weekday convenience or weekend treat.

⚠️ With 44 orders, each hour-of-day or day-of-week bar represents very few
observations (some as low as 1–2). Do not over-interpret the shape of these distributions —
they will shift materially with more data.

![](charts/04_time_patterns.png)

---

## 5. Discount Analysis

| Metric | Value |
| --- | --- |
| Total Discount Received (₹) | ₹2905.45 |
| Avg Discount per Order (₹) | ₹66.03 |
| Median Discount per Order (₹) | ₹74.99 |
| Orders with Discount | 26 of 44 |
| % Orders with any Discount | 59.1% |
| Avg Discount % (on discounted orders) | 21.6% |

**Restaurants where you saved the most:**

| Restaurant | Total Discount (₹) |
| --- | --- |
| The Good Bowl | 511.37 |
| KOMBOZZ by Thalappakatti | 474.95 |
| Ambur Star Briyani | 399.97 |
| Thalassery Restaurant | 349.94 |
| Zaitoon | 249.99 |
| Dindigul Thalappakatti - Since 1957
 | 233.45 |
| Chai Galli | 161.99 |
| Nandhana Palace | 160.0 |
| ITC Master Chef Creations | 158.0 |
| ITC Aashirvaad Soul Creations | 98.0 |

**Observation:** ₹2905 saved in total across 44 orders.
26 of 44 orders (59%) received at least one
item-level discount. Mean discount (₹66) exceeds median (₹75),
indicating a right-skewed distribution driven by a few heavily discounted orders.

**Interpretation:** Discounts are present but moderate. The mean and median are close, suggesting consistent rather than sporadic promotional activity.

⚠️ `item_total_discount` captures item-level offer discounts only.
Order-level coupons (e.g., SWIGGYIT, TRYNEW codes) applied at checkout
are **not** reflected in this field — actual savings may be higher.
Interpret total discount as a lower bound.

![](charts/05_discount_analysis.png)

---
