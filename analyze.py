import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

DB_PATH      = "swiggy.db"
CHARTS_DIR   = "charts"
ANALYSIS_FILE = "analysis.md"

os.makedirs(CHARTS_DIR, exist_ok=True)
sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
plt.rcParams["font.family"] = "DejaVu Sans"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def md_table(df):
    cols = list(df.columns)
    header = "| " + " | ".join(cols) + " |"
    sep    = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows   = ["| " + " | ".join(str(row[c]) for c in cols) + " |"
              for _, row in df.iterrows()]
    return "\n".join([header, sep] + rows)


def save(fig, name):
    path = f"{CHARTS_DIR}/{name}"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------

conn = sqlite3.connect(DB_PATH)
df_orders = pd.read_sql_query("SELECT * FROM orders", conn)
df_items  = pd.read_sql_query("SELECT * FROM order_items", conn)
conn.close()

df_orders["order_time"] = pd.to_datetime(df_orders["order_time"])

n_orders = len(df_orders)
n_items  = len(df_items)
date_min = df_orders["order_time"].min().strftime("%d %b %Y")
date_max = df_orders["order_time"].max().strftime("%d %b %Y")

sections = []

def section(text):
    sections.append(text)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

section(f"""# Swiggy Order Analysis

**Dataset:** {n_orders} delivered orders · {n_items} items
**Period:** {date_min} → {date_max}
**Generated:** {pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")}

> ⚠️ **Statistical caveat:** n={n_orders} is a small sample.
> All observations are descriptive only — patterns here reflect recent
> ordering history, not long-term behaviour. Treat percentages and rankings
> as indicative, not conclusive.

---
""")


# ===========================================================================
# 1. SPENDING SUMMARY
# ===========================================================================

ot = df_orders["order_total"]

total  = ot.sum()
mean   = ot.mean()
median = ot.median()
std    = ot.std(ddof=1)
iqr    = ot.quantile(0.75) - ot.quantile(0.25)
skew   = ot.skew()
kurt   = ot.kurtosis()
q1, q3 = ot.quantile(0.25), ot.quantile(0.75)

stats_df = pd.DataFrame({
    "Metric": [
        "n (orders)", "Total Spent (₹)", "Mean (₹)", "Median (₹)",
        "Std Dev (₹)", "IQR (₹)", "Min (₹)", "Max (₹)",
        "Q1 (₹)", "Q3 (₹)", "Skewness", "Excess Kurtosis",
    ],
    "Value": [
        n_orders, f"{total:.2f}", f"{mean:.2f}", f"{median:.2f}",
        f"{std:.2f}", f"{iqr:.2f}", f"{ot.min():.2f}", f"{ot.max():.2f}",
        f"{q1:.2f}", f"{q3:.2f}", f"{skew:.3f}", f"{kurt:.3f}",
    ],
})

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
fig.suptitle(f"Order Spend Distribution  (n={n_orders})", fontweight="bold")

sns.histplot(ot, kde=True, ax=axes[0], color="steelblue", bins="auto")
axes[0].axvline(mean,   color="red",   linestyle="--", label=f"Mean ₹{mean:.0f}")
axes[0].axvline(median, color="green", linestyle="--", label=f"Median ₹{median:.0f}")
axes[0].set_xlabel("Order Total (₹)")
axes[0].set_ylabel("Frequency")
axes[0].set_title("Distribution of Order Totals")
axes[0].legend()

sns.boxplot(y=ot, ax=axes[1], color="steelblue")
axes[1].set_ylabel("Order Total (₹)")
axes[1].set_title("Boxplot — spread & outliers")

chart1 = save(fig, "01_spending_summary.png")

skew_note = (
    f"Mean (₹{mean:.0f}) exceeds median (₹{median:.0f}) — the distribution is "
    f"right-skewed (skewness = {skew:.2f}), pulled upward by a few large orders."
    if skew > 0.5 else
    f"Mean (₹{mean:.0f}) and median (₹{median:.0f}) are close — spend is "
    f"relatively symmetric (skewness = {skew:.2f})."
)

flag1 = (
    f"⚠️ Mean and median diverge by ₹{abs(mean - median):.0f} — "
    "report median as the typical order value, not mean."
    if abs(mean - median) > 50 else
    "✅ Mean and median are close — either is a fair summary of central tendency."
)

section(f"""## 1. Spending Summary

{md_table(stats_df)}

**Observation:** {skew_note}
The IQR (₹{iqr:.0f}) captures the middle 50% of orders, ranging from ₹{q1:.0f} to ₹{q3:.0f}.

**Interpretation:** Total spend of ₹{total:.0f} across {n_orders} orders.
A high standard deviation (₹{std:.0f}) relative to the mean signals meaningful
variability — not every order is the same size, and occasional splurges are visible.

{flag1}
⚠️ n={n_orders} — a single high-value outlier order shifts both mean and std dev noticeably.

![]({chart1})

---
""")


# ===========================================================================
# 2. VEG VS NON-VEG
# ===========================================================================

vc = (df_items["veg_classifier"]
      .value_counts()
      .reset_index()
      .rename(columns={"veg_classifier": "Category", "count": "Count"}))
vc["Percentage (%)"] = (vc["Count"] / vc["Count"].sum() * 100).round(1)

# Also compute: how many orders had ≥1 non-veg item
orders_with_nonveg = (
    df_items[df_items["veg_classifier"] == "NONVEG"]["order_id"].nunique()
)
pct_orders_nonveg = orders_with_nonveg / n_orders * 100

dominant     = vc.iloc[0]["Category"]
dominant_pct = vc.iloc[0]["Percentage (%)"]

color_map = {"VEG": "#4CAF50", "NONVEG": "#F44336", "EGG": "#FF9800"}
bar_colors = [color_map.get(c, "steelblue") for c in vc["Category"]]

fig, ax = plt.subplots(figsize=(8, 4))
bars = ax.barh(vc["Category"], vc["Count"], color=bar_colors)
for bar, pct in zip(bars, vc["Percentage (%)"]):
    ax.text(bar.get_width() + 0.4, bar.get_y() + bar.get_height() / 2,
            f"{pct}%", va="center", fontsize=11)
ax.set_xlabel("Number of Items Ordered")
ax.set_title(f"Veg vs Non-Veg Breakdown  (n={n_items} items)", fontweight="bold")
ax.set_xlim(0, vc["Count"].max() * 1.2)
plt.tight_layout()
chart2 = save(fig, "02_veg_nonveg.png")

section(f"""## 2. Veg vs Non-Veg Breakdown

{md_table(vc)}

*Additionally: {orders_with_nonveg} of {n_orders} orders ({pct_orders_nonveg:.0f}%) contained at least one non-veg item.*

**Observation:** {dominant} is the dominant category at {dominant_pct}% of all items ordered.
{orders_with_nonveg} orders ({pct_orders_nonveg:.0f}%) included at least one non-veg item.

**Interpretation:** {"A non-veg preference is clear across most orders. Even orders from veg-forward restaurants may include non-veg items." if "NONVEG" in dominant else "A veg-forward ordering pattern is consistent across the history. Non-veg items appear occasionally but are not the primary choice."}

⚠️ This counts **item rows**, not orders. An order with 3 veg items and 1 non-veg
contributes 3 to VEG — inflating the veg share without reflecting intent.
Always cross-reference with the order-level count above.

![]({chart2})

---
""")


# ===========================================================================
# 3. TOP RESTAURANTS
# ===========================================================================

rest = (df_orders
        .groupby("restaurant_name")
        .agg(
            Orders=("order_id", "count"),
            Total_Spend=("order_total", "sum"),
            Avg_Order=("order_total", "mean"),
        )
        .sort_values("Orders", ascending=False)
        .reset_index()
        .rename(columns={"restaurant_name": "Restaurant",
                          "Total_Spend": "Total Spend (₹)",
                          "Avg_Order": "Avg Order (₹)"}))
rest["Total Spend (₹)"] = rest["Total Spend (₹)"].round(2)
rest["Avg Order (₹)"]   = rest["Avg Order (₹)"].round(2)

top_count = rest.iloc[0]["Restaurant"]
top_spend = rest.sort_values("Total Spend (₹)", ascending=False).iloc[0]["Restaurant"]
repeat_restaurants = (rest["Orders"] > 1).sum()

top10_c = rest.nlargest(10, "Orders").sort_values("Orders")
top10_s = rest.nlargest(10, "Total Spend (₹)").sort_values("Total Spend (₹)")

fig, axes = plt.subplots(1, 2, figsize=(15, 6))
fig.suptitle("Top Restaurants", fontweight="bold")

axes[0].barh(top10_c["Restaurant"], top10_c["Orders"], color="steelblue")
for i, v in enumerate(top10_c["Orders"]):
    axes[0].text(v + 0.05, i, str(v), va="center")
axes[0].set_xlabel("Number of Orders")
axes[0].set_title("By Order Count")

axes[1].barh(top10_s["Restaurant"], top10_s["Total Spend (₹)"], color="coral")
for i, v in enumerate(top10_s["Total Spend (₹)"]):
    axes[1].text(v + 5, i, f"₹{v:.0f}", va="center", fontsize=9)
axes[1].set_xlabel("Total Spend (₹)")
axes[1].set_title("By Total Spend (₹)")

plt.tight_layout()
chart3 = save(fig, "03_top_restaurants.png")

section(f"""## 3. Top Restaurants

{md_table(rest)}

**Observation:** '{top_count}' leads by order frequency. '{top_spend}' accounts for the
highest cumulative spend. {repeat_restaurants} of {len(rest)} restaurants were ordered
from more than once.

**Interpretation:** Repeat orders signal habit or strong preference.
A restaurant with high total spend but few orders suggests premium pricing —
worth checking if value matches cost. Restaurants ordered only once may have
been one-off explorations.

⚠️ With {n_orders} orders across {len(rest)} restaurants, most appear only once.
"Top restaurant" here is a weak signal — even 2 orders is statistically marginal.
Rankings will stabilise with a larger order history.

![]({chart3})

---
""")


# ===========================================================================
# 4. ORDER TIME PATTERNS
# ===========================================================================

df_orders["hour"]       = df_orders["order_time"].dt.hour
df_orders["day_name"]   = df_orders["order_time"].dt.day_name()
df_orders["month_year"] = df_orders["order_time"].dt.to_period("M").astype(str)

def meal_period(h):
    if   6  <= h < 11: return "Breakfast (6–10)"
    elif 11 <= h < 15: return "Lunch (11–14)"
    elif 15 <= h < 18: return "Snacks (15–17)"
    elif 18 <= h < 23: return "Dinner (18–22)"
    else:              return "Late Night (23–5)"

df_orders["meal_period"] = df_orders["hour"].apply(meal_period)

period_order = ["Breakfast (6–10)", "Lunch (11–14)", "Snacks (15–17)",
                "Dinner (18–22)", "Late Night (23–5)"]
period_counts = (df_orders["meal_period"]
                 .value_counts()
                 .reindex(period_order, fill_value=0)
                 .reset_index()
                 .rename(columns={"meal_period": "Meal Period", "count": "Orders"}))

days_order  = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
hour_counts = df_orders.groupby("hour").size().reindex(range(24), fill_value=0)
day_counts  = (df_orders.groupby("day_name").size()
               .reindex(days_order, fill_value=0))

peak_hour   = int(hour_counts.idxmax())
peak_day    = day_counts.idxmax()
peak_period = period_counts.iloc[0]["Meal Period"]

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle(f"Order Time Patterns  (n={n_orders})", fontweight="bold")

axes[0].bar(hour_counts.index, hour_counts.values, color="steelblue", width=0.8)
axes[0].axvspan(11, 15, alpha=0.1, color="green",  label="Lunch")
axes[0].axvspan(18, 23, alpha=0.1, color="orange", label="Dinner")
axes[0].set_xlabel("Hour of Day (24h)")
axes[0].set_ylabel("Orders")
axes[0].set_title("Orders by Hour of Day")
axes[0].set_xticks(range(0, 24, 2))
axes[0].legend(fontsize=9)

axes[1].bar(day_counts.index, day_counts.values, color="coral")
axes[1].set_xlabel("Day of Week")
axes[1].set_ylabel("Orders")
axes[1].set_title("Orders by Day of Week")
plt.setp(axes[1].xaxis.get_majorticklabels(), rotation=30, ha="right")

plt.tight_layout()
chart4 = save(fig, "04_time_patterns.png")

section(f"""## 4. Order Time Patterns

**Orders by meal period:**

{md_table(period_counts)}

**Observation:** Peak ordering hour is {peak_hour}:00, peak day is {peak_day},
and {peak_period} is the dominant meal period with {period_counts.iloc[0]['Orders']} orders.

**Interpretation:** {"Dinner dominance is consistent with ordering after work — food delivery as a substitute for cooking in the evening." if "Dinner" in peak_period else f"Orders cluster around {peak_period} — suggesting this is the primary use case for Swiggy in this dataset."}
The day-of-week pattern can reveal whether delivery is a weekday convenience or weekend treat.

⚠️ With {n_orders} orders, each hour-of-day or day-of-week bar represents very few
observations (some as low as 1–2). Do not over-interpret the shape of these distributions —
they will shift materially with more data.

![]({chart4})

---
""")


# ===========================================================================
# 5. DISCOUNT ANALYSIS
# ===========================================================================

disc = (df_items
        .groupby("order_id")
        .agg(
            total_discount=("item_total_discount", "sum"),
            total_subtotal=("subtotal", "sum"),
        )
        .reset_index())
disc["discount_pct"] = (disc["total_discount"] / disc["total_subtotal"] * 100).round(1)

total_disc        = disc["total_discount"].sum()
avg_disc          = disc["total_discount"].mean()
median_disc       = disc["total_discount"].median()
orders_discounted = (disc["total_discount"] > 0).sum()
pct_discounted    = orders_discounted / len(disc) * 100
avg_disc_pct      = disc[disc["total_discount"] > 0]["discount_pct"].mean()

disc_summary = pd.DataFrame({
    "Metric": [
        "Total Discount Received (₹)", "Avg Discount per Order (₹)",
        "Median Discount per Order (₹)", "Orders with Discount",
        "% Orders with any Discount", "Avg Discount % (on discounted orders)",
    ],
    "Value": [
        f"₹{total_disc:.2f}", f"₹{avg_disc:.2f}", f"₹{median_disc:.2f}",
        f"{orders_discounted} of {len(disc)}", f"{pct_discounted:.1f}%",
        f"{avg_disc_pct:.1f}%",
    ],
})

rest_disc = (df_orders
             .merge(disc, on="order_id")
             .groupby("restaurant_name")["total_discount"]
             .sum()
             .sort_values(ascending=False)
             .reset_index()
             .rename(columns={"restaurant_name": "Restaurant",
                               "total_discount": "Total Discount (₹)"}))
rest_disc["Total Discount (₹)"] = rest_disc["Total Discount (₹)"].round(2)
rest_disc_nonzero = rest_disc[rest_disc["Total Discount (₹)"] > 0]

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle(f"Discount Analysis  (n={n_orders})", fontweight="bold")

sns.histplot(disc["total_discount"], bins="auto", kde=True,
             ax=axes[0], color="mediumseagreen")
axes[0].axvline(avg_disc,    color="red",  linestyle="--", label=f"Mean ₹{avg_disc:.0f}")
axes[0].axvline(median_disc, color="blue", linestyle="--", label=f"Median ₹{median_disc:.0f}")
axes[0].set_xlabel("Total Discount per Order (₹)")
axes[0].set_ylabel("Frequency")
axes[0].set_title("Distribution of Per-Order Discounts")
axes[0].legend()

top_disc_rest = rest_disc_nonzero.head(10).sort_values("Total Discount (₹)")
axes[1].barh(top_disc_rest["Restaurant"], top_disc_rest["Total Discount (₹)"],
             color="mediumseagreen")
for i, v in enumerate(top_disc_rest["Total Discount (₹)"]):
    axes[1].text(v + 1, i, f"₹{v:.0f}", va="center", fontsize=9)
axes[1].set_xlabel("Total Discount Received (₹)")
axes[1].set_title("Restaurants Where You Saved Most")

plt.tight_layout()
chart5 = save(fig, "05_discount_analysis.png")

section(f"""## 5. Discount Analysis

{md_table(disc_summary)}

**Restaurants where you saved the most:**

{md_table(rest_disc_nonzero.head(10))}

**Observation:** ₹{total_disc:.0f} saved in total across {n_orders} orders.
{orders_discounted} of {n_orders} orders ({pct_discounted:.0f}%) received at least one
item-level discount. Mean discount (₹{avg_disc:.0f}) exceeds median (₹{median_disc:.0f}),
indicating a right-skewed distribution driven by a few heavily discounted orders.

**Interpretation:** {"Discounts are frequent and meaningful — Swiggy promotions are actively reducing the bill on most orders. The large gap between mean and median discount suggests occasional deep-discount orders (e.g., 50%+ off) that are not representative of the typical order." if avg_disc > median_disc * 1.3 else "Discounts are present but moderate. The mean and median are close, suggesting consistent rather than sporadic promotional activity."}

⚠️ `item_total_discount` captures item-level offer discounts only.
Order-level coupons (e.g., SWIGGYIT, TRYNEW codes) applied at checkout
are **not** reflected in this field — actual savings may be higher.
Interpret total discount as a lower bound.

![]({chart5})

---
""")


# ===========================================================================
# 6. ORDER VALUE DECOMPOSITION
# ===========================================================================

decomp = (df_items
          .groupby("order_id")
          .agg(food=("subtotal", "sum"),
               packing=("packing_charges", "sum"),
               tax=("gst", "sum"))
          .reset_index())
decomp = decomp.merge(df_orders[["order_id", "order_total", "order_time"]], on="order_id")
decomp = decomp.sort_values("order_time").reset_index(drop=True)
decomp["unaccounted"] = (decomp["order_total"]
                         - decomp["food"]
                         - decomp["packing"]
                         - decomp["tax"]).round(2)

total_food     = decomp["food"].sum()
total_packing  = decomp["packing"].sum()
total_tax      = decomp["tax"].sum()
total_unacct   = decomp["unaccounted"].sum()
grand_total    = decomp["order_total"].sum()

pct_food    = total_food    / grand_total * 100
pct_packing = total_packing / grand_total * 100
pct_tax     = total_tax     / grand_total * 100
pct_unacct  = total_unacct  / grand_total * 100

decomp_summary = pd.DataFrame({
    "Component":      ["Food (subtotal)", "Packing Charges", "GST", "Other / Unaccounted"],
    "Total (₹)":      [f"₹{total_food:.2f}", f"₹{total_packing:.2f}",
                        f"₹{total_tax:.2f}", f"₹{total_unacct:.2f}"],
    "Share (%)":      [f"{pct_food:.1f}%", f"{pct_packing:.1f}%",
                        f"{pct_tax:.1f}%", f"{pct_unacct:.1f}%"],
})

fig, axes = plt.subplots(1, 2, figsize=(15, 6))
fig.suptitle(f"Order Value Decomposition  (n={n_orders})", fontweight="bold")

# Stacked bar per order (sorted by date)
labels   = [f"#{i+1}" for i in range(len(decomp))]
x        = np.arange(len(decomp))
width    = 0.7
c_food, c_pack, c_tax, c_unacct = "#4C9BE8", "#F4A261", "#E76F51", "#A8DADC"

p1 = axes[0].bar(x, decomp["food"],        width, label="Food",     color=c_food)
p2 = axes[0].bar(x, decomp["packing"],     width, bottom=decomp["food"],
                  label="Packing", color=c_pack)
p3 = axes[0].bar(x, decomp["tax"],         width,
                  bottom=decomp["food"] + decomp["packing"],
                  label="GST", color=c_tax)
p4 = axes[0].bar(x, decomp["unaccounted"], width,
                  bottom=decomp["food"] + decomp["packing"] + decomp["tax"],
                  label="Other", color=c_unacct)
axes[0].set_xlabel("Order (chronological)")
axes[0].set_ylabel("Amount (₹)")
axes[0].set_title("Per-Order Cost Breakdown")
axes[0].set_xticks([])
axes[0].legend(loc="upper left", fontsize=9)

# Aggregate pie
sizes      = [total_food, total_packing, total_tax, max(total_unacct, 0)]
clrs       = [c_food, c_pack, c_tax, c_unacct]
legend_lbl = [
    f"Food          ₹{total_food:.0f}",
    f"Packing       ₹{total_packing:.0f}",
    f"GST           ₹{total_tax:.0f}",
    f"Other         ₹{max(total_unacct, 0):.0f}",
]
wedges, _, autotexts = axes[1].pie(
    sizes, colors=clrs, autopct="%1.1f%%",
    startangle=140, pctdistance=0.75
)
for at in autotexts:
    at.set_fontsize(10)
axes[1].legend(wedges, legend_lbl, title="Component",
               loc="lower center", bbox_to_anchor=(0.5, -0.18),
               fontsize=9, frameon=True)
axes[1].set_title("Overall Spend Composition")

plt.tight_layout()
chart6 = save(fig, "06_order_decomposition.png")

section(f"""## 6. Order Value Decomposition

{md_table(decomp_summary)}

**Observation:** Food (subtotal) accounts for {pct_food:.1f}% of total spend (₹{total_food:.0f}).
Packing charges contribute {pct_packing:.1f}% (₹{total_packing:.0f}) and GST {pct_tax:.1f}%
(₹{total_tax:.0f}). The remaining {pct_unacct:.1f}% (₹{total_unacct:.0f}) is unaccounted
at item level — likely delivery fees or platform charges applied at the order level.

**Interpretation:** {"Packing charges and GST together form a non-trivial surcharge on top of menu prices — effectively increasing your bill beyond what item prices suggest. This is the hidden cost of delivery." if (pct_packing + pct_tax) > 10 else "The bulk of spend is food cost — fees and taxes are a relatively small add-on in this dataset."}
The "Other" component, if large, warrants checking whether delivery fees are being
captured in the raw order data but not at the item level.

⚠️ `subtotal` at item level = base_price × quantity, before discounts.
The decomposition uses pre-discount food cost — actual food paid (`final_price` sum)
would be lower. This shows where the list-price money goes, not the discounted amount.
⚠️ Unaccounted amount may be negative for some orders if discounts reduce item totals
below the captured order_total — treat it as a reconciliation residual, not real spend.

![]({chart6})

---
""")


# ===========================================================================
# 7. SPENDING TREND OVER TIME
# ===========================================================================

monthly = (df_orders
           .groupby("month_year")
           .agg(total=("order_total", "sum"),
                count=("order_id", "count"),
                avg=("order_total", "mean"))
           .reset_index()
           .rename(columns={"month_year": "Month", "total": "Total Spend (₹)",
                             "count": "Orders", "avg": "Avg Order (₹)"}))
monthly["Total Spend (₹)"] = monthly["Total Spend (₹)"].round(2)
monthly["Avg Order (₹)"]   = monthly["Avg Order (₹)"].round(2)
monthly["Cumulative (₹)"]  = monthly["Total Spend (₹)"].cumsum().round(2)

# Rolling mean (5-order window) on chronologically sorted orders
df_orders_sorted = df_orders.sort_values("order_time").reset_index(drop=True)
df_orders_sorted["rolling_mean"] = (df_orders_sorted["order_total"]
                                    .rolling(window=5, min_periods=1).mean())

fig, axes = plt.subplots(2, 1, figsize=(13, 9))
fig.suptitle("Spending Trend Over Time", fontweight="bold")

# Monthly bars + cumulative line
ax2 = axes[0].twinx()
bars = axes[0].bar(monthly["Month"], monthly["Total Spend (₹)"],
                   color="steelblue", alpha=0.7, label="Monthly Spend")
ax2.plot(monthly["Month"], monthly["Cumulative (₹)"],
         color="red", marker="o", linewidth=2, label="Cumulative")
axes[0].set_xlabel("")
axes[0].set_ylabel("Monthly Spend (₹)", color="steelblue")
ax2.set_ylabel("Cumulative Spend (₹)", color="red")
axes[0].set_title("Monthly Spend + Cumulative Total")
plt.setp(axes[0].xaxis.get_majorticklabels(), rotation=30, ha="right")
axes[0].legend(loc="upper left")
ax2.legend(loc="upper center")
for bar, val in zip(bars, monthly["Total Spend (₹)"]):
    axes[0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 20,
                 f"₹{val:.0f}", ha="center", fontsize=8)

# Order-level scatter + rolling mean
axes[1].scatter(range(len(df_orders_sorted)), df_orders_sorted["order_total"],
                color="steelblue", alpha=0.5, s=40, label="Individual order")
axes[1].plot(range(len(df_orders_sorted)), df_orders_sorted["rolling_mean"],
             color="red", linewidth=2, label="5-order rolling mean")
axes[1].set_xlabel("Order sequence (oldest → newest)")
axes[1].set_ylabel("Order Total (₹)")
axes[1].set_title("Order-Level Spend with Rolling Mean (window=5)")
axes[1].legend()

plt.tight_layout()
chart7 = save(fig, "07_spending_trend.png")

spend_direction = ("upward" if monthly["Total Spend (₹)"].iloc[-1] >
                   monthly["Total Spend (₹)"].iloc[0] else "downward")
most_active_month = monthly.loc[monthly["Orders"].idxmax(), "Month"]
highest_month     = monthly.loc[monthly["Total Spend (₹)"].idxmax(), "Month"]

section(f"""## 7. Spending Trend Over Time

{md_table(monthly)}

**Observation:** Monthly spend shows a {spend_direction} trend from the first to the last month.
{most_active_month} had the most orders ({monthly.loc[monthly['Orders'].idxmax(), 'Orders']})
and {highest_month} had the highest total spend
(₹{monthly['Total Spend (₹)'].max():.0f}).

**Interpretation:** {"An upward trend may reflect growing reliance on food delivery, lifestyle changes, or increased household size. Cross-check against the month with highest avg order value — a spike there suggests fewer but more expensive orders rather than more frequent ordering." if spend_direction == "upward" else "A downward trend may reflect growing home cooking, reduced disposable income, or the data simply capturing a wind-down period. Check whether order frequency or order size (avg order value) drove the drop."}

⚠️ This dataset covers only the last ~45 orders accessible via the web API.
The trend reflects a short window ({len(monthly)} months) and may not represent
long-term behaviour. Interpret month-on-month changes with caution given low
order counts per month (avg {n_orders // max(len(monthly), 1)} orders/month).

![]({chart7})

---
""")


# ===========================================================================
# 8. DISCOUNT EFFECTIVENESS BY CATEGORY
# ===========================================================================

cat_disc = (df_items
            .groupby("category")
            .agg(
                items=("item_name", "count"),
                avg_base=("base_price", "mean"),
                avg_final=("final_price", "mean"),
                total_discount=("item_total_discount", "sum"),
                total_subtotal=("subtotal", "sum"),
            )
            .reset_index())
cat_disc["discount_pct"] = (cat_disc["total_discount"] /
                             cat_disc["total_subtotal"] * 100).round(1)
cat_disc["avg_base"]     = cat_disc["avg_base"].round(2)
cat_disc["avg_final"]    = cat_disc["avg_final"].round(2)
cat_disc = cat_disc.sort_values("discount_pct", ascending=False)

cat_table = (cat_disc
             .sort_values("items", ascending=False)
             .rename(columns={
                 "category": "Category", "items": "Items Ordered",
                 "avg_base": "Avg Base Price (₹)", "avg_final": "Avg Final Price (₹)",
                 "discount_pct": "Discount %",
             })
             .drop(columns=["total_discount", "total_subtotal"]))

never_discounted = cat_disc[cat_disc["discount_pct"] == 0]["category"].tolist()
most_discounted  = cat_disc.iloc[0]

# Chart 8a — Discount % per category
top_cats = cat_disc[cat_disc["discount_pct"] > 0].sort_values("discount_pct")
fig8a, ax = plt.subplots(figsize=(10, max(4, len(top_cats) * 0.5)))
ax.barh(top_cats["category"], top_cats["discount_pct"], color="mediumseagreen")
for i, v in enumerate(top_cats["discount_pct"]):
    ax.text(v + 0.3, i, f"{v}%", va="center", fontsize=9)
ax.set_xlabel("Discount % (of subtotal)")
ax.set_title("Discount % by Food Category", fontweight="bold")
ax.set_xlim(0, top_cats["discount_pct"].max() * 1.25)
plt.tight_layout()
chart8a = save(fig8a, "08a_discount_pct_by_category.png")

# Chart 8b — Base vs Final price per category
cat_price = cat_disc.sort_values("avg_base", ascending=False).head(12)
x = np.arange(len(cat_price))
w = 0.35
fig8b, ax = plt.subplots(figsize=(12, 5))
ax.bar(x - w/2, cat_price["avg_base"],  w, label="Base Price",  color="#4C9BE8")
ax.bar(x + w/2, cat_price["avg_final"], w, label="Final Price", color="#E76F51")
ax.set_xticks(x)
ax.set_xticklabels(cat_price["category"], rotation=35, ha="right", fontsize=9)
ax.set_ylabel("Avg Price per Item (₹)")
ax.set_title("Base vs Final Price by Category", fontweight="bold")
ax.legend(fontsize=10)
plt.tight_layout()
chart8b = save(fig8b, "08b_base_vs_final_price.png")

section(f"""## 8. Discount Effectiveness by Category

{md_table(cat_table)}

**Observation:** '{most_discounted['category']}' receives the highest discount
at {most_discounted['discount_pct']}% off subtotal.
{len(never_discounted)} categories — {', '.join(never_discounted[:5])}{"..." if len(never_discounted) > 5 else ""} —
are never discounted.

**Interpretation:** Categories with consistent discounts are where Swiggy promotions
are targeted — often staples or high-competition items (rice bowls, biryani).
Categories with zero discounts are either low-volume items with no active offers
or premium items restaurants protect from discounting.
If your most-ordered categories are never discounted, you're paying full menu price
every time — worth checking competitor restaurants for the same dish at lower price.

⚠️ Discount % is calculated as item_total_discount / subtotal at item level.
Categories with only 1–2 items ordered may show extreme values (100% or 0%)
that are not representative — check the "Items Ordered" column before drawing conclusions.

![]({chart8a})

![]({chart8b})

---
""")


# ---------------------------------------------------------------------------
# Write analysis.md
# ---------------------------------------------------------------------------

with open(ANALYSIS_FILE, "w") as f:
    f.write("\n".join(sections))

print(f"✓ {ANALYSIS_FILE} written")
print(f"✓ Charts saved to {CHARTS_DIR}/")
print(f"  " + "\n  ".join(os.listdir(CHARTS_DIR)))
