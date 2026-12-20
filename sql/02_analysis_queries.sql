-- =====================================================================
-- 02_analysis_queries.sql  -  15 business questions answered in SQL
-- Works on MySQL 8.0+ and MariaDB 10.5+ (uses CTEs and window functions)
--
-- Definitions used throughout:
--   * Valid order  = order_status NOT IN ('canceled', 'unavailable')
--   * Revenue      = SUM(order_items.price)  (product sales, excludes freight)
--   * Full months  = Jan 2017 - Aug 2018 (2016 and Sep-Oct 2018 are incomplete)
--   * Customer     = customer_unique_id (customer_id changes with every order)
-- =====================================================================
USE olist_ecommerce;


-- Q1. Overall business KPIs
SELECT
    COUNT(DISTINCT o.order_id)                              AS total_orders,
    COUNT(DISTINCT c.customer_unique_id)                    AS total_customers,
    ROUND(SUM(oi.price), 2)                                 AS total_revenue,
    ROUND(SUM(oi.price) / COUNT(DISTINCT o.order_id), 2)    AS avg_order_value,
    ROUND(SUM(oi.freight_value) / SUM(oi.price) * 100, 1)   AS freight_pct_of_revenue
FROM orders o
JOIN customers   c  ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id   = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable');


-- Q2. Monthly revenue, orders and month-over-month growth (window function LAG)
WITH monthly AS (
    SELECT
        DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS month,
        COUNT(DISTINCT o.order_id)                       AS orders,
        SUM(oi.price)                                    AS revenue
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m')
)
SELECT
    month,
    orders,
    ROUND(revenue, 2) AS revenue,
    ROUND((revenue - LAG(revenue) OVER (ORDER BY month))
          / LAG(revenue) OVER (ORDER BY month) * 100, 1) AS mom_growth_pct
FROM monthly
ORDER BY month;


-- Q3. Year-over-year: Jan-Aug 2017 vs Jan-Aug 2018
SELECT
    YEAR(o.order_purchase_timestamp)  AS year,
    COUNT(DISTINCT o.order_id)        AS orders,
    ROUND(SUM(oi.price), 2)           AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND MONTH(o.order_purchase_timestamp) BETWEEN 1 AND 8
  AND YEAR(o.order_purchase_timestamp) IN (2017, 2018)
GROUP BY YEAR(o.order_purchase_timestamp)
ORDER BY year;


-- Q4. Top 10 product categories by revenue, with share of total (window SUM)
WITH cat AS (
    SELECT
        COALESCE(t.product_category_name_english, 'unknown') AS category,
        COUNT(DISTINCT oi.order_id)                          AS orders,
        SUM(oi.price)                                        AS revenue
    FROM order_items oi
    JOIN orders o    ON o.order_id   = oi.order_id
    JOIN products p  ON p.product_id = oi.product_id
    LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY t.product_category_name_english
)
SELECT
    category,
    orders,
    ROUND(revenue, 2)                                   AS revenue,
    ROUND(revenue / SUM(revenue) OVER () * 100, 1)      AS revenue_share_pct,
    RANK() OVER (ORDER BY revenue DESC)                 AS revenue_rank
FROM cat
ORDER BY revenue DESC
LIMIT 10;


-- Q5. Pareto check: how many categories make up 80% of revenue? (running total)
WITH cat AS (
    SELECT COALESCE(t.product_category_name_english, 'unknown') AS category,
           SUM(oi.price) AS revenue
    FROM order_items oi
    JOIN orders o    ON o.order_id   = oi.order_id
    JOIN products p  ON p.product_id = oi.product_id
    LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY t.product_category_name_english
),
running AS (
    SELECT category, revenue,
           SUM(revenue) OVER (ORDER BY revenue DESC ROWS UNBOUNDED PRECEDING)
             / SUM(revenue) OVER () * 100 AS cumulative_pct,
           ROW_NUMBER() OVER (ORDER BY revenue DESC) AS category_rank
    FROM cat
)
SELECT
    (SELECT COUNT(*) FROM cat)                                   AS total_categories,
    MIN(category_rank)                                           AS categories_for_80pct_revenue
FROM running
WHERE cumulative_pct >= 80;


-- Q6. Revenue and orders by customer state (top 10)
SELECT
    c.customer_state                                       AS state,
    COUNT(DISTINCT o.order_id)                             AS orders,
    ROUND(SUM(oi.price), 2)                                AS revenue,
    ROUND(SUM(oi.price) / COUNT(DISTINCT o.order_id), 2)   AS avg_order_value
FROM orders o
JOIN customers   c  ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id   = o.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
GROUP BY c.customer_state
ORDER BY revenue DESC
LIMIT 10;


-- Q7. Delivery performance: average days and late-delivery rate by state
SELECT
    c.customer_state AS state,
    COUNT(*)         AS delivered_orders,
    ROUND(AVG(DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp)), 1) AS avg_delivery_days,
    ROUND(AVG(DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) > 0) * 100, 1) AS late_pct
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
HAVING COUNT(*) >= 100
ORDER BY late_pct DESC;


-- Q8. KEY QUESTION: does late delivery hurt review scores?
SELECT
    CASE WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) > 0
         THEN 'Late' ELSE 'On time' END                   AS delivery_status,
    COUNT(*)                                              AS orders,
    ROUND(AVG(r.review_score), 2)                         AS avg_review_score,
    ROUND(AVG(r.review_score <= 2) * 100, 1)              AS pct_bad_reviews_1_2_stars
FROM orders o
JOIN order_reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY CASE WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) > 0
              THEN 'Late' ELSE 'On time' END;


-- Q9. Review score by how many days late (bucketed)
SELECT
    CASE
        WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) <= 0 THEN '0. On time / early'
        WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) <= 3 THEN '1. 1-3 days late'
        WHEN DATEDIFF(o.order_delivered_customer_date, o.order_estimated_delivery_date) <= 7 THEN '2. 4-7 days late'
        ELSE '3. 8+ days late'
    END                              AS lateness_bucket,
    COUNT(*)                         AS orders,
    ROUND(AVG(r.review_score), 2)    AS avg_review_score
FROM orders o
JOIN order_reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY lateness_bucket
ORDER BY lateness_bucket;


-- Q10. Payment methods: share of orders and average installments
SELECT
    payment_type,
    COUNT(DISTINCT order_id)                                        AS orders,
    ROUND(COUNT(DISTINCT order_id) * 100.0
          / (SELECT COUNT(DISTINCT order_id) FROM order_payments), 1) AS order_share_pct,
    ROUND(AVG(payment_installments), 1)                             AS avg_installments,
    ROUND(AVG(payment_value), 2)                                    AS avg_payment_value
FROM order_payments
WHERE payment_type <> 'not_defined'
GROUP BY payment_type
ORDER BY orders DESC;


-- Q11. Repeat customers: how many buy more than once, and how much more they spend
WITH per_customer AS (
    SELECT c.customer_unique_id,
           COUNT(DISTINCT o.order_id) AS orders,
           SUM(oi.price)              AS spend
    FROM orders o
    JOIN customers   c  ON c.customer_id = o.customer_id
    JOIN order_items oi ON oi.order_id   = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_unique_id
)
SELECT
    CASE WHEN orders = 1 THEN 'One-time' ELSE 'Repeat' END AS customer_type,
    COUNT(*)                                               AS customers,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1)     AS customer_share_pct,
    ROUND(AVG(spend), 2)                                   AS avg_lifetime_spend,
    ROUND(SUM(spend) * 100.0 / SUM(SUM(spend)) OVER (), 1) AS revenue_share_pct
FROM per_customer
GROUP BY CASE WHEN orders = 1 THEN 'One-time' ELSE 'Repeat' END;


-- Q12. Top 10 sellers by revenue with their average review score
SELECT
    oi.seller_id,
    s.seller_state,
    COUNT(DISTINCT oi.order_id)       AS orders,
    ROUND(SUM(oi.price), 2)           AS revenue,
    ROUND(AVG(r.review_score), 2)     AS avg_review_score
FROM order_items oi
JOIN orders  o ON o.order_id  = oi.order_id
JOIN sellers s ON s.seller_id = oi.seller_id
LEFT JOIN order_reviews r ON r.order_id = oi.order_id
WHERE o.order_status NOT IN ('canceled', 'unavailable')
GROUP BY oi.seller_id, s.seller_state
ORDER BY revenue DESC
LIMIT 10;


-- Q13. When do customers shop? Orders by weekday and hour band
SELECT
    DAYNAME(order_purchase_timestamp)                    AS weekday,
    SUM(HOUR(order_purchase_timestamp) BETWEEN 0 AND 5)  AS night_0_5,
    SUM(HOUR(order_purchase_timestamp) BETWEEN 6 AND 11) AS morning_6_11,
    SUM(HOUR(order_purchase_timestamp) BETWEEN 12 AND 17) AS afternoon_12_17,
    SUM(HOUR(order_purchase_timestamp) BETWEEN 18 AND 23) AS evening_18_23,
    COUNT(*)                                             AS total_orders
FROM orders
GROUP BY DAYNAME(order_purchase_timestamp), DAYOFWEEK(order_purchase_timestamp)
ORDER BY DAYOFWEEK(order_purchase_timestamp);


-- Q14. Order cancellation / unavailability rate by month
SELECT
    DATE_FORMAT(order_purchase_timestamp, '%Y-%m')                     AS month,
    COUNT(*)                                                           AS orders,
    ROUND(AVG(order_status IN ('canceled', 'unavailable')) * 100, 2)   AS lost_order_pct
FROM orders
WHERE order_purchase_timestamp >= '2017-01-01'
  AND order_purchase_timestamp <  '2018-09-01'
GROUP BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')
ORDER BY month;


-- Q15. Best category in each state (window ROW_NUMBER with PARTITION BY)
WITH state_cat AS (
    SELECT c.customer_state AS state,
           COALESCE(t.product_category_name_english, 'unknown') AS category,
           SUM(oi.price) AS revenue
    FROM order_items oi
    JOIN orders o    ON o.order_id    = oi.order_id
    JOIN customers c ON c.customer_id = o.customer_id
    JOIN products p  ON p.product_id  = oi.product_id
    LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_state, t.product_category_name_english
),
ranked AS (
    SELECT state, category, revenue,
           ROW_NUMBER() OVER (PARTITION BY state ORDER BY revenue DESC) AS rn
    FROM state_cat
)
SELECT state, category AS top_category, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE rn = 1
ORDER BY revenue DESC;
