"""Step 4 - RFM customer segmentation (Recency, Frequency, Monetary).

Output: data/processed/customers_rfm.csv (one row per real customer)
Run:  python src/rfm.py   (needs data/processed/orders_master.csv)
"""
import pandas as pd

from config import PROCESSED_DIR


def score_quintile(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Score 1-5 by quintile. rank(method='first') avoids errors from tied values."""
    ranks = series.rank(method="first", ascending=ascending)
    return pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def segment(row) -> str:
    r, f, m = row["R"], row["F"], row["M"]
    if r >= 4 and f >= 2 and m >= 4:
        return "Champions"
    if f >= 2:
        return "Loyal"
    if r >= 4 and m >= 4:
        return "Big New Spenders"
    if r >= 4:
        return "Recent"
    if r <= 2 and m >= 4:
        return "At Risk (High Value)"
    if r <= 2:
        return "Lost"
    return "Needs Attention"


def build_rfm(orders: pd.DataFrame) -> pd.DataFrame:
    valid = orders[orders["is_valid"] & orders["revenue"].notna()].copy()
    valid["order_purchase_timestamp"] = pd.to_datetime(valid["order_purchase_timestamp"])
    snapshot = valid["order_purchase_timestamp"].max() + pd.Timedelta(days=1)

    rfm = valid.groupby("customer_unique_id").agg(
        last_purchase=("order_purchase_timestamp", "max"),
        frequency=("order_id", "nunique"),
        monetary=("revenue", "sum"),
        state=("customer_state", "first"),
    ).reset_index()
    rfm["recency_days"] = (snapshot - rfm["last_purchase"]).dt.days

    rfm["R"] = score_quintile(rfm["recency_days"], ascending=False)   # recent = high score
    rfm["M"] = score_quintile(rfm["monetary"], ascending=True)
    # 97% of customers buy once, so quintiles do not work for frequency: use fixed bins
    rfm["F"] = pd.cut(rfm["frequency"], bins=[0, 1, 2, 3, 5, 10**6], labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["RFM_score"] = rfm["R"].astype(str) + rfm["F"].astype(str) + rfm["M"].astype(str)
    rfm["segment"] = rfm.apply(segment, axis=1)
    return rfm


def main() -> None:
    orders = pd.read_csv(PROCESSED_DIR / "orders_master.csv")
    rfm = build_rfm(orders)
    rfm.to_csv(PROCESSED_DIR / "customers_rfm.csv", index=False)
    summary = (rfm.groupby("segment")
                  .agg(customers=("customer_unique_id", "count"),
                       avg_recency_days=("recency_days", "mean"),
                       avg_orders=("frequency", "mean"),
                       avg_spend=("monetary", "mean"),
                       revenue=("monetary", "sum"))
                  .sort_values("revenue", ascending=False))
    summary["customer_pct"] = summary["customers"] / summary["customers"].sum() * 100
    summary["revenue_pct"] = summary["revenue"] / summary["revenue"].sum() * 100
    print(summary.round(1).to_string())


if __name__ == "__main__":
    main()
