"""Step 2 - Create the MySQL database and load the 9 CSV files into it.

Reads MySQL credentials from .env (copy .env.example to .env first).
Run:  python src/load_to_mysql.py
"""
import sys
import time

import numpy as np
import pandas as pd
import pymysql

from config import RAW_DIR, RAW_FILES, SQL_DIR, load_env

CHUNK = 5000

# Two categories in products have no English name in the official translation file
EXTRA_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_and_food_preparers",
}

DATE_COLS = {
    "orders": ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
               "order_delivered_customer_date", "order_estimated_delivery_date"],
    "order_items": ["shipping_limit_date"],
    "order_reviews": ["review_creation_date", "review_answer_timestamp"],
}


def read(name: str) -> pd.DataFrame:
    path = RAW_DIR / RAW_FILES[name]
    if not path.exists():
        sys.exit(f"Missing {path}. Run  python src/download_data.py  first.")
    return pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False, na_values=[""])


def prepare() -> dict:
    """Read every CSV and shape it to match sql/01_schema.sql."""
    t = {}

    t["customers"] = read("customers")
    t["customers"]["customer_zip_code_prefix"] = t["customers"]["customer_zip_code_prefix"].str.zfill(5)

    t["sellers"] = read("sellers")
    t["sellers"]["seller_zip_code_prefix"] = t["sellers"]["seller_zip_code_prefix"].str.zfill(5)

    tr = read("category_translation")
    extra = pd.DataFrame(list(EXTRA_TRANSLATIONS.items()), columns=tr.columns)
    t["category_translation"] = pd.concat([tr, extra]).drop_duplicates("product_category_name")

    p = read("products").rename(columns={
        "product_name_lenght": "product_name_length",
        "product_description_lenght": "product_description_length",
    })
    num = [c for c in p.columns if c not in ("product_id", "product_category_name")]
    p[num] = p[num].apply(pd.to_numeric).astype("Int64")
    t["products"] = p

    g = read("geolocation")
    g["geolocation_zip_code_prefix"] = g["geolocation_zip_code_prefix"].str.zfill(5)
    g[["geolocation_lat", "geolocation_lng"]] = g[["geolocation_lat", "geolocation_lng"]].astype(float)
    t["geolocation"] = (g.groupby("geolocation_zip_code_prefix")
                         .agg(lat=("geolocation_lat", "mean"), lng=("geolocation_lng", "mean"),
                              city=("geolocation_city", "first"), state=("geolocation_state", "first"))
                         .reset_index().rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"})
                         .round({"lat": 6, "lng": 6}))

    t["orders"] = read("orders")
    t["order_items"] = read("order_items")
    t["order_payments"] = read("order_payments")
    t["order_reviews"] = read("order_reviews")

    for table, cols in DATE_COLS.items():
        for c in cols:
            t[table][c] = pd.to_datetime(t[table][c])
    return t


def to_rows(df: pd.DataFrame):
    """Convert a DataFrame to plain Python tuples with None for missing values."""
    obj = df.astype(object).where(df.notna(), None)
    rows = []
    for rec in obj.itertuples(index=False, name=None):
        rows.append(tuple(v.to_pydatetime() if isinstance(v, pd.Timestamp)
                          else (v.item() if isinstance(v, np.generic) else v) for v in rec))
    return rows


def run_schema(cur) -> None:
    sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    for stmt in "\n".join(lines).split(";"):
        if stmt.strip():
            cur.execute(stmt)


# Parent tables first so foreign keys are satisfied
LOAD_ORDER = ["customers", "sellers", "category_translation", "products", "geolocation",
              "orders", "order_items", "order_payments", "order_reviews"]


def main() -> int:
    cfg = load_env()
    print("Reading CSV files ...")
    tables = prepare()

    conn = pymysql.connect(host=cfg["host"], port=cfg["port"], user=cfg["user"],
                           password=cfg["password"], charset="utf8mb4", autocommit=False)
    try:
        with conn.cursor() as cur:
            print("Creating database and tables (sql/01_schema.sql) ...")
            run_schema(cur)
            cur.execute(f"USE {cfg['db']}")
            for name in LOAD_ORDER:
                df = tables[name]
                cols = ", ".join(df.columns)
                marks = ", ".join(["%s"] * len(df.columns))
                stmt = f"INSERT INTO {name} ({cols}) VALUES ({marks})"
                rows = to_rows(df)
                start = time.time()
                for i in range(0, len(rows), CHUNK):
                    cur.executemany(stmt, rows[i:i + CHUNK])
                conn.commit()
                cur.execute(f"SELECT COUNT(*) FROM {name}")
                count = cur.fetchone()[0]
                print(f"  {name:<22}{count:>9,} rows  ({time.time() - start:.1f}s)")
                if count != len(df):
                    raise RuntimeError(f"{name}: expected {len(df)} rows, found {count}")
    finally:
        conn.close()
    print("All tables loaded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
