# E-Commerce Sales & Customer Analytics

End-to-end analysis of **~100,000 real orders** from Olist, a Brazilian online marketplace (2016-2018):
a MySQL database, 15 business questions answered in SQL, Python data cleaning and EDA,
RFM customer segmentation, and a Power BI dashboard.

**Tools:** MySQL · SQL (joins, CTEs, window functions) · Python (Pandas, NumPy, SciPy, Matplotlib) · Jupyter · Power BI

---

## Key findings

| # | Finding | Number |
| --- | --- | --- |
| 1 | **Late delivery destroys ratings.** Late orders average 2.27 stars vs 4.29 on time, and 62% of late orders get a 1-2 star review (vs 9%). | t-test p < 0.001 |
| 2 | **Strong growth.** Revenue for Jan-Aug 2018 was **138% higher** than Jan-Aug 2017. | R$13.5M total revenue |
| 3 | **Black Friday peak.** November 2017 was the best month: **+52%** vs October. | R$1.0M in one month |
| 4 | **Revenue is concentrated.** **18 of 74** categories make up 80% of revenue; health & beauty leads with 9.3%. | Pareto |
| 5 | **The Northeast is underserved.** Alagoas (AL) has a **21% late rate** and 24-day average delivery, vs 4.4% and 8 days in São Paulo. | 6.7% late overall |
| 6 | **Almost nobody comes back.** Only **3.0%** of customers ordered more than once. | 94,983 customers |
| 7 | **A win-back opportunity.** The "At Risk (High Value)" segment is **14.8% of customers but 28.9% of revenue**, and hasn't ordered in ~13 months. | RFM |

All numbers are computed by the code: see [`reports/findings.md`](reports/findings.md).

### Recommendations
1. Fix delivery partners and estimates in the Northeast states (AL, MA, PI, CE, SE).
2. Run a win-back campaign for the 14,013 "At Risk (High Value)" customers.
3. Launch a loyalty / second-purchase offer: repeat buyers spend **~1.9x more** (R$260 vs R$138).
4. Plan stock, logistics and marketing around November and the top 18 categories.

---

## Power BI dashboard

![Power BI dashboard](reports/figures/powerbi_dashboard.png)

Open `powerbi/ecommerce_dashboard.pbip` in Power BI Desktop after running the pipeline. Set the `DataFolder`
parameter (**Transform data > Edit parameters**) to the full path of your `data/processed/` folder, ending
with a backslash, then click **Refresh**.

---

## Charts

| | |
| --- | --- |
| ![Monthly revenue](reports/figures/01_monthly_revenue.png) | ![Top categories](reports/figures/02_top_categories.png) |
| ![Review vs delivery](reports/figures/03_review_vs_delivery.png) | ![Late rate by state](reports/figures/04_late_rate_by_state.png) |
| ![RFM segments](reports/figures/05_rfm_segments.png) | ![Orders heatmap](reports/figures/06_orders_heatmap.png) |

---

## Project structure

```
E-Commerce-Sales-Customer-Analytics/
├── data/
│   ├── raw/                  # 9 original CSVs (downloaded by script, not committed)
│   └── processed/            # cleaned tables for analysis and Power BI (generated)
├── sql/
│   ├── 01_schema.sql         # database, 9 tables, primary & foreign keys
│   └── 02_analysis_queries.sql  # 15 business questions
├── src/
│   ├── config.py             # paths and settings
│   ├── download_data.py      # step 1: get the data
│   ├── load_to_mysql.py      # step 2: create and load the MySQL database
│   ├── build_dataset.py      # step 3: clean and join into analysis tables
│   ├── rfm.py                # step 4: RFM customer segmentation
│   ├── make_charts.py        # step 5: charts + findings
│   └── run_all.py            # runs everything in order
├── notebooks/
│   └── ecommerce_analysis.ipynb   # the full analysis story, with outputs
├── powerbi/
│   ├── ecommerce_dashboard.pbip  # the dashboard (Power BI project)
│   └── POWERBI_GUIDE.md      # dashboard layout and DAX measures
└── reports/
    ├── figures/              # chart images
    └── findings.md           # key numbers (auto-generated)
```

## Data model

9 tables linked by keys: `orders` is the centre, joined to `customers`, `order_items`
(-> `products`, `sellers`), `order_payments` and `order_reviews`.

```
customers ──< orders ──< order_items >── products >── category_translation
                 │              └──────> sellers
                 ├──< order_payments
                 └──< order_reviews
```

## SQL highlights

The 15 queries in [`sql/02_analysis_queries.sql`](sql/02_analysis_queries.sql) cover KPIs, monthly
growth (`LAG`), category share (`SUM() OVER ()`), Pareto running totals, delivery performance by state,
late delivery vs reviews, payment methods, repeat customers, top sellers, shopping times, and the best
category per state (`ROW_NUMBER() OVER (PARTITION BY ...)`). They run on MySQL 8 and MariaDB,
including strict `ONLY_FULL_GROUP_BY` mode.

```sql
-- Does late delivery hurt review scores?
SELECT CASE WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) > 0
            THEN 'Late' ELSE 'On time' END       AS delivery_status,
       COUNT(*)                                  AS orders,
       ROUND(AVG(r.review_score), 2)             AS avg_review_score,
       ROUND(AVG(r.review_score <= 2) * 100, 1)  AS pct_bad_reviews
FROM orders o
JOIN order_reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
GROUP BY delivery_status;
```

## Data cleaning decisions

- Canceled and unavailable orders (1.2%) are excluded from revenue.
- An order is **late** only if delivered after the promised calendar day.
- Trends use full months only: **Jan 2017 - Aug 2018** (2016 and Sep-Oct 2018 are incomplete).
- `customer_unique_id` is used as the real customer (`customer_id` changes per order).
- `review_id` is not unique in the source (814 repeats), so the table key is `(review_id, order_id)`;
  for analysis, the latest review per order is kept.
- 610 products have no category (`unknown`); 2 categories missing from the translation file were added.
- The 1M-row geolocation file is reduced to one averaged point per zip-code prefix.
- Revenue = product price (freight is reported separately, ~16.6% of revenue).

---

## How to run

**Requirements:** Python 3.10+, and MySQL 8 if you want the database step.

```bash
git clone https://github.com/Ritesh9140/E-Commerce-Sales-Customer-Analytics.git
cd E-Commerce-Sales-Customer-Analytics
pip install -r requirements.txt

# Python pipeline: download -> clean -> RFM -> charts
python src/run_all.py

# Optional: MySQL database
copy .env.example .env          # (Mac/Linux: cp .env.example .env) then add your MySQL password
python src/load_to_mysql.py     # creates olist_ecommerce and loads all 9 tables
mysql -u root -p < sql/02_analysis_queries.sql   # in Command Prompt (PowerShell: use MySQL Workbench, or
                                                # Get-Content sql/02_analysis_queries.sql | mysql -u root -p)

# Explore the analysis
jupyter notebook notebooks/ecommerce_analysis.ipynb
```

## Data source and licence

Dataset: **Brazilian E-Commerce Public Dataset by Olist**, from Olist's official repository
[olist/work-at-olist-data](https://github.com/olist/work-at-olist-data) (MIT licence), also on
[Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The data is anonymised real
commercial data. Values are in Brazilian reais (R$).

## Author

**Ritesh Kumar Singh** · [GitHub](https://github.com/Ritesh9140) · [LinkedIn](https://linkedin.com/in/ritesh-singh-377b95255)
