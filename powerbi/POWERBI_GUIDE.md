# Power BI dashboard: build guide

Build this yourself in **Power BI Desktop** (free, Windows). It takes about 1-2 hours.
When it's done, save it as `powerbi/ecommerce_dashboard.pbix`, export a screenshot to
`reports/figures/powerbi_dashboard.png`, and commit both.

## 1. Load the data

Run the Python pipeline first (`python src/run_all.py`), then in Power BI:
**Home > Get data > Text/CSV** and load these three files from `data/processed/`:

| File | Grain | Used for |
| --- | --- | --- |
| `orders_master.csv` | one row per order | KPIs, trend, delivery, reviews, map |
| `order_items_enriched.csv` | one row per item | categories, sellers |
| `customers_rfm.csv` | one row per customer | RFM segments |

(Or connect straight to MySQL: **Get data > MySQL database**, server `localhost`, database `olist_ecommerce`.)

In **Power Query**, check these column types:
- `order_purchase_timestamp`, `order_delivered_customer_date`, `order_estimated_delivery_date` = Date/Time
- `is_valid`, `is_late`, `in_full_months` = True/False
- `revenue`, `freight`, `price`, `monetary` = Decimal number

## 2. Relationships (Model view)

- `order_items_enriched[order_id]` many-to-one `orders_master[order_id]`
- `orders_master[customer_unique_id]` many-to-one `customers_rfm[customer_unique_id]`

## 3. DAX measures

Create a blank table called `_Measures` and add:

```DAX
Valid Orders = CALCULATE ( DISTINCTCOUNT ( orders_master[order_id] ), orders_master[is_valid] = TRUE () )

Revenue = CALCULATE ( SUM ( orders_master[revenue] ), orders_master[is_valid] = TRUE () )

Avg Order Value = DIVIDE ( [Revenue], [Valid Orders] )

Customers = CALCULATE ( DISTINCTCOUNT ( orders_master[customer_unique_id] ), orders_master[is_valid] = TRUE () )

Late Delivery % =
DIVIDE (
    CALCULATE ( COUNTROWS ( orders_master ), orders_master[is_late] = TRUE () ),
    CALCULATE ( COUNTROWS ( orders_master ), NOT ISBLANK ( orders_master[is_late] ) )
)

Avg Review Score = AVERAGE ( orders_master[review_score] )

Bad Review % =
DIVIDE (
    CALCULATE ( COUNTROWS ( orders_master ), orders_master[review_score] <= 2, NOT ISBLANK ( orders_master[review_score] ) ),
    CALCULATE ( COUNTROWS ( orders_master ), NOT ISBLANK ( orders_master[review_score] ) )
)

Revenue MoM % =
VAR CurrentRev = [Revenue]
VAR PrevRev = CALCULATE ( [Revenue], DATEADD ( orders_master[order_purchase_timestamp].[Date], -1, MONTH ) )
RETURN DIVIDE ( CurrentRev - PrevRev, PrevRev )
```

Format `Late Delivery %`, `Bad Review %` and `Revenue MoM %` as percentages.

## 4. Page layout (one page, 16:9)

| Area | Visual | Fields |
| --- | --- | --- |
| Top row | 5 **Card** visuals | Revenue, Valid Orders, Customers, Avg Order Value, Late Delivery % |
| Left, large | **Line chart**: revenue by month | X: `purchase_month`, Y: Revenue. Filter `in_full_months` = True |
| Right | **Bar chart**: top 10 categories | Y: `category`, X: `price` (Sum). Top N filter = 10 by price |
| Bottom left | **Filled map** or **bar chart** by state | Location: `customer_state`, Values: Revenue, Tooltip: Late Delivery % |
| Bottom middle | **Column chart**: review score, late vs on time | X: `is_late`, Y: Avg Review Score |
| Bottom right | **Bar chart**: RFM segments | Y: `customers_rfm[segment]`, X: count of customers + sum of `monetary` |
| Top-right corner | **Slicers** | Year (from purchase timestamp), `customer_state`, `payment_type` |

Tips: use one main colour (blue) for all bars, and only highlight what matters (for example
late orders in orange). Add a title text box: "Olist E-Commerce Performance 2017-2018".

## 5. What to say about it in an interview

- "Cards show the KPIs; slicers let a manager filter by year, state and payment type."
- "The delivery chart shows late orders average about 2.3 stars vs 4.3 on time."
- "The RFM chart shows a high-value group that hasn't ordered in over a year: a win-back target."
