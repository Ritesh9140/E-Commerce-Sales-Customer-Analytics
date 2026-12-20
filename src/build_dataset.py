"""Step 3 - Clean the raw CSVs and build analysis-ready tables.

Outputs (in data/processed/):
  orders_master.csv        one row per order: customer, value, delivery and review metrics
  order_items_enriched.csv one row per item: category (English), seller, price, freight
Run:  python src/build_dataset.py
"""
import pandas as pd

from config import RAW_DIR, RAW_FILES, PROCESSED_DIR

VALID_EXCLUDE = {"canceled", "unavailable"}
EXTRA_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_and_food_preparers",
}


def read(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / RAW_FILES[name], encoding="utf-8-sig", **kw)


def build_items() -> pd.DataFrame:
    items = read("order_items", parse_dates=["shipping_limit_date"])
    products = read("products")[["product_id", "product_category_name"]]
    tr = read("category_translation")
    tr = pd.concat([tr, pd.DataFrame(list(EXTRA_TRANSLATIONS.items()), columns=tr.columns)])
    sellers = read("sellers", dtype={"seller_zip_code_prefix": str})[["seller_id", "seller_state"]]

    df = (items.merge(products, on="product_id", how="left")
               .merge(tr, on="product_category_name", how="left")
               .merge(sellers, on="seller_id", how="left"))
    df["category"] = df["product_category_name_english"].fillna("unknown")
    return df.drop(columns=["product_category_name", "product_category_name_english"])


def build_orders(items: pd.DataFrame) -> pd.DataFrame:
    date_cols = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
                 "order_delivered_customer_date", "order_estimated_delivery_date"]
    orders = read("orders", parse_dates=date_cols)
    customers = read("customers", dtype={"customer_zip_code_prefix": str})
    payments = read("order_payments")
    reviews = read("order_reviews", parse_dates=["review_creation_date", "review_answer_timestamp"])

    # Item totals per order
    item_agg = items.groupby("order_id").agg(
        n_items=("order_item_id", "count"),
        revenue=("price", "sum"),
        freight=("freight_value", "sum"),
        n_sellers=("seller_id", "nunique"),
        main_category=("category", lambda s: s.mode().iat[0]),
    ).reset_index()

    # Payment summary per order (main method = largest payment)
    pay = payments.sort_values("payment_value", ascending=False)
    pay_agg = pay.groupby("order_id").agg(
        payment_total=("payment_value", "sum"),
        payment_type=("payment_type", "first"),
        installments=("payment_installments", "max"),
    ).reset_index()

    # Some orders have more than one review: keep the latest one
    rev = (reviews.sort_values("review_answer_timestamp")
                  .drop_duplicates("order_id", keep="last")[["order_id", "review_score"]])

    df = (orders.merge(customers, on="customer_id", how="left")
                .merge(item_agg, on="order_id", how="left")
                .merge(pay_agg, on="order_id", how="left")
                .merge(rev, on="order_id", how="left"))

    # Derived columns
    df["is_valid"] = ~df["order_status"].isin(VALID_EXCLUDE)
    df["purchase_month"] = df["order_purchase_timestamp"].dt.to_period("M").astype(str)
    df["purchase_weekday"] = df["order_purchase_timestamp"].dt.day_name()
    df["purchase_hour"] = df["order_purchase_timestamp"].dt.hour
    delivered = df["order_delivered_customer_date"].notna() & (df["order_status"] == "delivered")
    df["delivery_days"] = (df["order_delivered_customer_date"] - df["order_purchase_timestamp"]).dt.days.where(delivered)
    df["days_late"] = (df["order_delivered_customer_date"].dt.normalize()
                       - df["order_estimated_delivery_date"].dt.normalize()).dt.days.where(delivered)
    # Late = delivered after the promised calendar day (the estimate has no time of day)
    df["is_late"] = (df["days_late"] > 0).where(delivered)
    df["in_full_months"] = df["order_purchase_timestamp"].between("2017-01-01", "2018-08-31 23:59:59")
    return df


def main() -> None:
    items = build_items()
    orders = build_orders(items)

    # Basic data-quality checks: fail loudly instead of producing wrong numbers
    assert orders["order_id"].is_unique, "duplicate order_id in orders_master"
    assert len(orders) == 99441, f"expected 99,441 orders, got {len(orders):,}"
    assert items["category"].notna().all()

    items.to_csv(PROCESSED_DIR / "order_items_enriched.csv", index=False)
    orders.to_csv(PROCESSED_DIR / "orders_master.csv", index=False)
    print(f"orders_master.csv        {len(orders):>8,} rows")
    print(f"order_items_enriched.csv {len(items):>8,} rows")


if __name__ == "__main__":
    main()
