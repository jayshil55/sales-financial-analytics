-- Business analytics queries for database/sales.db.
--
-- Each statement is preceded by a "-- name:" marker so the pipeline can
-- execute it independently and record its results. Statements are separated
-- by semicolons; no statement may contain an internal semicolon.
--
-- Conventions:
--   * revenue = SUM(sales), profit = SUM(profit)
--   * profit margin = SUM(profit) / SUM(sales) * 100 (0 when revenue is 0)
--   * orders = COUNT(DISTINCT order_id)


-- name: total_revenue
-- description: Total revenue across all order lines (USD).
SELECT
    ROUND(SUM(sales), 4)            AS total_revenue,
    COUNT(*)                        AS order_lines
FROM sales;


-- name: total_profit
-- description: Total profit across all order lines (USD). Negative values are preserved.
SELECT
    ROUND(SUM(profit), 4)           AS total_profit,
    SUM(CASE WHEN profit < 0 THEN 1 ELSE 0 END) AS loss_making_lines
FROM sales;


-- name: overall_profit_margin
-- description: Profit margin calculated from totals, never as an average of row margins.
SELECT
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales;


-- name: distinct_orders
-- description: Count of distinct order identifiers (repeated order lines are not double counted).
SELECT
    COUNT(DISTINCT order_id)        AS total_orders
FROM sales;


-- name: average_order_value
-- description: Average order value = total revenue / distinct orders.
SELECT
    CASE
        WHEN COUNT(DISTINCT order_id) = 0 THEN 0.0
        ELSE ROUND(SUM(sales) * 1.0 / COUNT(DISTINCT order_id), 6)
    END                             AS average_order_value
FROM sales;


-- name: units_sold
-- description: Total units sold and distinct customers.
SELECT
    SUM(quantity)                   AS units_sold,
    COUNT(DISTINCT customer_id)     AS unique_customers
FROM sales;


-- name: monthly_revenue
-- description: Monthly revenue, profit, order volume and margin.
SELECT
    year_month,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    COUNT(DISTINCT order_id)        AS orders,
    SUM(quantity)                   AS units,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY year_month
ORDER BY year_month;


-- name: monthly_profit
-- description: Monthly profit with month-over-month growth using a window function.
WITH monthly AS (
    SELECT
        year_month,
        SUM(sales)  AS revenue,
        SUM(profit) AS profit
    FROM sales
    GROUP BY year_month
)
SELECT
    year_month,
    ROUND(revenue, 4)               AS revenue,
    ROUND(profit, 4)                AS profit,
    ROUND(LAG(profit) OVER (ORDER BY year_month), 4) AS previous_month_profit,
    CASE
        WHEN LAG(profit) OVER (ORDER BY year_month) IS NULL THEN NULL
        WHEN LAG(profit) OVER (ORDER BY year_month) = 0 THEN NULL
        ELSE ROUND(
            (profit - LAG(profit) OVER (ORDER BY year_month)) * 100.0
            / ABS(LAG(profit) OVER (ORDER BY year_month)), 4)
    END                             AS profit_mom_growth_pct
FROM monthly
ORDER BY year_month;


-- name: yearly_revenue_growth
-- description: Year-over-year revenue growth using the LAG window function.
WITH yearly AS (
    SELECT
        order_year,
        SUM(sales)  AS revenue,
        SUM(profit) AS profit
    FROM sales
    GROUP BY order_year
)
SELECT
    order_year,
    ROUND(revenue, 4)               AS revenue,
    ROUND(profit, 4)                AS profit,
    ROUND(LAG(revenue) OVER (ORDER BY order_year), 4) AS previous_year_revenue,
    CASE
        WHEN LAG(revenue) OVER (ORDER BY order_year) IS NULL THEN NULL
        WHEN LAG(revenue) OVER (ORDER BY order_year) = 0 THEN NULL
        ELSE ROUND(
            (revenue - LAG(revenue) OVER (ORDER BY order_year)) * 100.0
            / LAG(revenue) OVER (ORDER BY order_year), 4)
    END                             AS revenue_yoy_growth_pct
FROM yearly
ORDER BY order_year;


-- name: regional_performance
-- description: Revenue and profitability by sales region, with each region's share of revenue.
WITH regional AS (
    SELECT
        region,
        COUNT(DISTINCT state)       AS states,
        COUNT(DISTINCT order_id)    AS orders,
        SUM(sales)                  AS revenue,
        SUM(profit)                 AS profit
    FROM sales
    GROUP BY region
),
totals AS (
    SELECT SUM(revenue) AS total_revenue FROM regional
)
SELECT
    r.region,
    r.states,
    r.orders,
    ROUND(r.revenue, 4)             AS revenue,
    ROUND(r.profit, 4)              AS profit,
    CASE
        WHEN r.revenue = 0 THEN 0.0
        ELSE ROUND(r.profit * 100.0 / r.revenue, 6)
    END                             AS profit_margin_pct,
    ROUND(r.revenue * 100.0 / t.total_revenue, 4) AS revenue_share_pct
FROM regional AS r
CROSS JOIN totals AS t
ORDER BY r.revenue DESC;


-- name: category_performance
-- description: Revenue, profit and margin by product category.
SELECT
    category,
    COUNT(DISTINCT order_id)        AS orders,
    SUM(quantity)                   AS units,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY category
ORDER BY revenue DESC;


-- name: sub_category_performance
-- description: Revenue, profit and margin by sub-category within its category.
SELECT
    category,
    sub_category,
    COUNT(DISTINCT order_id)        AS orders,
    SUM(quantity)                   AS units,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY category, sub_category
ORDER BY profit DESC;


-- name: top_profitable_products
-- description: Ten products generating the most profit.
SELECT
    product_name,
    category,
    sub_category,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    SUM(quantity)                   AS units,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY product_name, category, sub_category
ORDER BY profit DESC
LIMIT 10;


-- name: largest_loss_making_products
-- description: Ten products with the largest cumulative losses (negative profit preserved).
SELECT
    product_name,
    category,
    sub_category,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    SUM(quantity)                   AS units,
    SUM(CASE WHEN profit < 0 THEN 1 ELSE 0 END) AS loss_lines
FROM sales
GROUP BY product_name, category, sub_category
HAVING SUM(profit) < 0
ORDER BY profit ASC
LIMIT 10;


-- name: discount_band_profitability
-- description: Profitability by discount band, ordered from no discount to deep discounts.
WITH banded AS (
    SELECT
        discount_band,
        CASE discount_band
            WHEN '0% (No Discount)' THEN 1
            WHEN '1-20%'            THEN 2
            WHEN '21-40%'           THEN 3
            WHEN '41-60%'           THEN 4
            WHEN '61%+'             THEN 5
            ELSE 6
        END AS band_order,
        sales,
        profit,
        quantity,
        order_id,
        discount
    FROM sales
)
SELECT
    discount_band,
    COUNT(DISTINCT order_id)        AS orders,
    SUM(quantity)                   AS units,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    ROUND(AVG(discount) * 100.0, 4) AS avg_discount_pct,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM banded
GROUP BY discount_band, band_order
ORDER BY band_order;


-- name: customer_segment_performance
-- description: Revenue and profitability by customer segment.
SELECT
    segment,
    COUNT(DISTINCT customer_id)     AS customers,
    COUNT(DISTINCT order_id)        AS orders,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    CASE
        WHEN COUNT(DISTINCT order_id) = 0 THEN 0.0
        ELSE ROUND(SUM(sales) * 1.0 / COUNT(DISTINCT order_id), 4)
    END                             AS average_order_value,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY segment
ORDER BY revenue DESC;


-- name: top_customers_by_revenue
-- description: Ten customers with the highest revenue.
SELECT
    customer_id,
    MAX(customer_name)              AS customer_name,
    MAX(segment)                    AS segment,
    COUNT(DISTINCT order_id)        AS orders,
    ROUND(SUM(sales), 4)            AS revenue,
    ROUND(SUM(profit), 4)           AS profit,
    CASE
        WHEN SUM(sales) = 0 THEN 0.0
        ELSE ROUND(SUM(profit) * 100.0 / SUM(sales), 6)
    END                             AS profit_margin_pct
FROM sales
GROUP BY customer_id
ORDER BY revenue DESC
LIMIT 10;


-- name: customer_concentration
-- description: Revenue concentration per customer with running share via window functions.
WITH customer_revenue AS (
    SELECT
        customer_id,
        SUM(sales) AS revenue
    FROM sales
    GROUP BY customer_id
),
ranked AS (
    SELECT
        customer_id,
        revenue,
        ROW_NUMBER() OVER (ORDER BY revenue DESC) AS revenue_rank,
        SUM(revenue) OVER (ORDER BY revenue DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_revenue,
        SUM(revenue) OVER () AS total_revenue
    FROM customer_revenue
)
SELECT
    customer_id,
    revenue_rank,
    ROUND(revenue, 4)                       AS revenue,
    ROUND(cumulative_revenue, 4)            AS cumulative_revenue,
    ROUND(cumulative_revenue * 100.0 / total_revenue, 4) AS cumulative_revenue_share_pct
FROM ranked
ORDER BY revenue_rank
LIMIT 25;


-- name: cumulative_revenue
-- description: Monthly revenue with cumulative total and share of overall revenue.
WITH monthly AS (
    SELECT
        year_month,
        SUM(sales)  AS revenue,
        SUM(profit) AS profit
    FROM sales
    GROUP BY year_month
)
SELECT
    year_month,
    ROUND(revenue, 4)               AS revenue,
    ROUND(profit, 4)                AS profit,
    ROUND(SUM(revenue) OVER (ORDER BY year_month), 4) AS cumulative_revenue,
    ROUND(
        SUM(revenue) OVER (ORDER BY year_month) * 100.0
        / SUM(revenue) OVER (), 4)  AS cumulative_share_pct
FROM monthly
ORDER BY year_month;
