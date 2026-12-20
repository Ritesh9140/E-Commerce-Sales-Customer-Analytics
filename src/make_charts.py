"""Step 5 - Compute the key findings and save the charts.

Outputs:
  reports/figures/*.png   6 charts used in the README
  reports/findings.md     the key numbers, computed from the data (nothing typed by hand)
Run:  python src/make_charts.py   (after build_dataset.py and rfm.py)
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from config import PROCESSED_DIR, FIG_DIR, ROOT

# Palette (validated categorical slots 1-2, single-hue blue ramp, neutral text inks)
BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE_RAMP = LinearSegmentedColormap.from_list("blue", ["#f4f8fd", "#9dc8f7", "#257de0", "#0e3d7e"])

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "axes.titlecolor": TEXT,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
})
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def brl(x, _=None):
    return f"R${x / 1e6:.1f}M" if x >= 1e6 else f"R${x / 1e3:.0f}K"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, facecolor="white")
    plt.close(fig)


def subtitle(ax, text):
    ax.text(0, 1.02, text, transform=ax.transAxes, color=TEXT_2, fontsize=9.5, va="bottom")


def main() -> None:
    orders = pd.read_csv(PROCESSED_DIR / "orders_master.csv", parse_dates=["order_purchase_timestamp"])
    items = pd.read_csv(PROCESSED_DIR / "order_items_enriched.csv")
    rfm = pd.read_csv(PROCESSED_DIR / "customers_rfm.csv")

    valid = orders[orders["is_valid"] & orders["revenue"].notna()]
    valid_ids = set(valid["order_id"])
    vitems = items[items["order_id"].isin(valid_ids)]
    f = {}  # findings

    # ---- KPIs
    f["orders"] = valid["order_id"].nunique()
    f["customers"] = valid["customer_unique_id"].nunique()
    f["revenue"] = valid["revenue"].sum()
    f["aov"] = f["revenue"] / f["orders"]

    # ---- 1. Monthly revenue trend
    full = valid[valid["in_full_months"]]
    monthly = full.groupby("purchase_month")["revenue"].sum()
    jan_aug = valid[valid["order_purchase_timestamp"].dt.month <= 8]
    yr = jan_aug.groupby(jan_aug["order_purchase_timestamp"].dt.year)["revenue"].sum()
    f["yoy_growth_pct"] = (yr[2018] / yr[2017] - 1) * 100
    f["peak_month"], f["peak_revenue"] = monthly.idxmax(), monthly.max()
    prev = monthly.shift(1)[f["peak_month"]]
    f["peak_mom_pct"] = (f["peak_revenue"] / prev - 1) * 100

    fig, ax = plt.subplots(figsize=(10, 4.6))
    x = pd.to_datetime(monthly.index)
    ax.plot(x, monthly.values, color=BLUE, lw=2, marker="o", ms=4.5,
            markeredgecolor="white", markeredgewidth=1)
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(brl))
    ax.set_ylim(0, monthly.max() * 1.18)
    px = pd.to_datetime(f["peak_month"])
    ax.annotate(f"Nov 2017 (Black Friday)\n{brl(f['peak_revenue'])}, +{f['peak_mom_pct']:.0f}% vs Oct",
                xy=(px, f["peak_revenue"]), xytext=(px - pd.Timedelta(days=200), f["peak_revenue"] * 1.06),
                color=TEXT, fontsize=9, arrowprops=dict(arrowstyle="-", color=TEXT_2, lw=0.8))
    ax.set_title("Monthly revenue, Jan 2017 - Aug 2018", pad=22)
    subtitle(ax, f"Jan-Aug 2018 revenue was {f['yoy_growth_pct']:.0f}% higher than Jan-Aug 2017")
    ax.grid(axis="x", visible=False)
    save(fig, "01_monthly_revenue.png")

    # ---- 2. Top 10 categories
    cat = vitems.groupby("category")["price"].sum().sort_values(ascending=False)
    share = cat / cat.sum() * 100
    f["n_categories"] = len(cat)
    f["cats_for_80pct"] = int((share.cumsum() < 80).sum() + 1)
    f["top_category"], f["top_category_share"] = share.index[0], share.iloc[0]
    top10 = cat.head(10)[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh([c.replace("_", " ") for c in top10.index], top10.values, color=BLUE, height=0.62)
    for i, v in enumerate(top10.values):
        ax.text(v + cat.max() * 0.01, i, f"{brl(v)}  ({v / cat.sum() * 100:.1f}%)",
                va="center", color=TEXT, fontsize=9)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(brl))
    ax.set_xlim(0, cat.max() * 1.28)
    ax.set_title("Top 10 product categories by revenue", pad=22)
    subtitle(ax, f"{f['cats_for_80pct']} of {f['n_categories']} categories make up 80% of revenue")
    ax.grid(axis="y", visible=False)
    save(fig, "02_top_categories.png")

    # ---- 3. Late delivery vs review score (key finding)
    d = orders[(orders["order_status"] == "delivered") & orders["is_late"].notna()
               & orders["review_score"].notna()].copy()
    d["is_late"] = d["is_late"].astype(bool)
    f["late_pct"] = d["is_late"].mean() * 100
    by_late = d.groupby("is_late")["review_score"].agg(["mean", lambda s: (s <= 2).mean() * 100])
    by_late.columns = ["avg", "bad_pct"]
    f["ontime_score"], f["late_score"] = by_late.loc[False, "avg"], by_late.loc[True, "avg"]
    f["ontime_bad"], f["late_bad"] = by_late.loc[False, "bad_pct"], by_late.loc[True, "bad_pct"]

    bins = [-10**6, 0, 3, 7, 10**6]
    labels = ["On time\nor early", "1-3 days\nlate", "4-7 days\nlate", "8+ days\nlate"]
    d["bucket"] = pd.cut(d["days_late"], bins=bins, labels=labels)
    bucket = d.groupby("bucket", observed=True)["review_score"].agg(["mean", "size"])
    f["very_late_score"] = bucket["mean"].iloc[-1]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ax.bar(range(len(bucket)), bucket["mean"], color=BLUE, width=0.58)
    for i, (m, n) in enumerate(zip(bucket["mean"], bucket["size"])):
        ax.text(i, m + 0.08, f"{m:.2f}", ha="center", color=TEXT, fontsize=11, fontweight="bold")
        ax.text(i, 0.12, f"{n:,} orders", ha="center", color="white", fontsize=8.5)
    ax.set_xticks(range(len(bucket)), labels)
    ax.set_ylim(0, 5)
    ax.set_ylabel("Average review score (1-5 stars)")
    ax.set_title("Late deliveries sharply lower review scores", pad=22)
    subtitle(ax, f"Bad reviews (1-2 stars): {f['ontime_bad']:.0f}% of on-time orders vs "
                 f"{f['late_bad']:.0f}% of late orders")
    ax.grid(axis="x", visible=False)
    save(fig, "03_review_vs_delivery.png")

    # ---- 4. Late delivery rate by state
    st = d.groupby("customer_state").agg(late=("is_late", "mean"), n=("order_id", "size"),
                                         days=("delivery_days", "mean"))
    st = st[st["n"] >= 100].sort_values("late", ascending=False)
    f["worst_state"], f["worst_state_late"] = st.index[0], st["late"].iloc[0] * 100
    f["sp_late"], f["sp_days"] = st.loc["SP", "late"] * 100, st.loc["SP", "days"]
    f["worst_state_days"] = st["days"].iloc[0]
    top = st.head(12)[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.barh(top.index, top["late"] * 100, color=BLUE, height=0.62)
    ax.axvline(f["late_pct"], color=TEXT_2, lw=1, ls="--")
    ax.text(f["late_pct"] + 0.3, -0.9, f"Average {f['late_pct']:.1f}%", color=TEXT_2, fontsize=8.5)
    for i, (v, dd) in enumerate(zip(top["late"] * 100, top["days"])):
        ax.text(v + 0.3, i, f"{v:.1f}%  ({dd:.0f} days avg)", va="center", color=TEXT, fontsize=9)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlim(0, st["late"].max() * 100 * 1.35)
    ax.set_ylim(-1.3, len(top) - 0.4)
    ax.set_title("States with the highest late-delivery rate", pad=22)
    subtitle(ax, f"Northeast states are late most often; SP (largest market) is late only {f['sp_late']:.1f}% of the time")
    ax.grid(axis="y", visible=False)
    save(fig, "04_late_rate_by_state.png")

    # ---- 5. RFM segments: share of customers vs share of revenue
    seg = rfm.groupby("segment").agg(customers=("customer_unique_id", "count"), revenue=("monetary", "sum"),
                                     recency=("recency_days", "mean"))
    seg["cust_pct"] = seg["customers"] / seg["customers"].sum() * 100
    seg["rev_pct"] = seg["revenue"] / seg["revenue"].sum() * 100
    seg = seg.sort_values("rev_pct")
    f["repeat_pct"] = (rfm["frequency"] > 1).mean() * 100
    risk = seg.loc["At Risk (High Value)"]
    f["risk_customers"], f["risk_cust_pct"], f["risk_rev_pct"], f["risk_recency"] = (
        int(risk["customers"]), risk["cust_pct"], risk["rev_pct"], risk["recency"])
    fig, ax = plt.subplots(figsize=(9, 5))
    y = range(len(seg))
    h = 0.36
    ax.barh([i + h / 2 + 0.02 for i in y], seg["rev_pct"], height=h, color=BLUE, label="Share of revenue")
    ax.barh([i - h / 2 - 0.02 for i in y], seg["cust_pct"], height=h, color=ORANGE, label="Share of customers")
    for i, (r, c) in enumerate(zip(seg["rev_pct"], seg["cust_pct"])):
        ax.text(r + 0.4, i + h / 2 + 0.02, f"{r:.1f}%", va="center", color=TEXT, fontsize=8.5)
        ax.text(c + 0.4, i - h / 2 - 0.02, f"{c:.1f}%", va="center", color=TEXT, fontsize=8.5)
    ax.set_yticks(list(y), seg.index)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlim(0, max(seg["rev_pct"].max(), seg["cust_pct"].max()) * 1.18)
    ax.legend(loc="lower right", frameon=False)
    ax.set_title("RFM customer segments", pad=22)
    subtitle(ax, f"'At Risk' customers are {f['risk_cust_pct']:.0f}% of buyers but {f['risk_rev_pct']:.0f}% "
                 f"of revenue, and last bought ~{f['risk_recency'] / 30:.0f} months ago")
    ax.grid(axis="y", visible=False)
    save(fig, "05_rfm_segments.png")

    # ---- 6. When customers shop: weekday x hour heatmap
    hm = (orders.pivot_table(index="purchase_weekday", columns="purchase_hour", values="order_id",
                             aggfunc="count").reindex(WEEKDAYS).fillna(0))
    busiest = hm.stack().idxmax()
    f["busiest_slot"] = f"{busiest[0]} {busiest[1]:02d}:00"
    fig, ax = plt.subplots(figsize=(10, 3.8))
    im = ax.imshow(hm.values, aspect="auto", cmap=BLUE_RAMP)
    ax.set_yticks(range(7), [w[:3] for w in WEEKDAYS])
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label("Orders", color=TEXT_2)
    cb.outline.set_visible(False)
    ax.set_title("When customers place orders", pad=22)
    subtitle(ax, "Most orders arrive on weekdays between 10:00 and 22:00; Saturday is the quietest day")
    save(fig, "06_orders_heatmap.png")

    write_findings(f)
    print("Saved 6 charts to reports/figures/ and reports/findings.md")


def write_findings(f: dict) -> None:
    lines = [
        "# Key findings (auto-generated by src/make_charts.py)",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Valid orders (excl. canceled/unavailable) | {f['orders']:,} |",
        f"| Unique customers | {f['customers']:,} |",
        f"| Product revenue | R${f['revenue']:,.0f} |",
        f"| Average order value | R${f['aov']:.2f} |",
        f"| Revenue growth, Jan-Aug 2018 vs Jan-Aug 2017 | +{f['yoy_growth_pct']:.0f}% |",
        f"| Peak month | {f['peak_month']} (+{f['peak_mom_pct']:.0f}% vs previous month) |",
        f"| Categories making up 80% of revenue | {f['cats_for_80pct']} of {f['n_categories']} |",
        f"| Top category | {f['top_category']} ({f['top_category_share']:.1f}% of revenue) |",
        f"| Delivered orders that arrived late | {f['late_pct']:.1f}% |",
        f"| Avg review: on time vs late | {f['ontime_score']:.2f} vs {f['late_score']:.2f} |",
        f"| 1-2 star reviews: on time vs late | {f['ontime_bad']:.1f}% vs {f['late_bad']:.1f}% |",
        f"| Avg review when 8+ days late | {f['very_late_score']:.2f} |",
        f"| Worst state for late delivery | {f['worst_state']} ({f['worst_state_late']:.1f}% late, "
        f"{f['worst_state_days']:.0f} days avg) |",
        f"| SP late rate / avg delivery days | {f['sp_late']:.1f}% / {f['sp_days']:.0f} days |",
        f"| Customers who bought more than once | {f['repeat_pct']:.1f}% |",
        f"| 'At Risk (High Value)' customers | {f['risk_customers']:,} ({f['risk_cust_pct']:.1f}% of customers, "
        f"{f['risk_rev_pct']:.1f}% of revenue) |",
        f"| Busiest hour slot | {f['busiest_slot']} |",
    ]
    (ROOT / "reports" / "findings.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
