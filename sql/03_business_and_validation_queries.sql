-- ============================================================================
-- NovaMart ETL - Business Analysis & Post-Load Validation SQL Queries
-- Member 4: Juved MahammadRafik Attar (Zaid) (Section 7 - All 10 Minimum Required Queries)
-- ============================================================================

USE NovaMart_ETL_DB;

-- Q1: Total orders and net sales loaded for a selected run_id
-- Replace the run_id parameter as needed.
SELECT
    run_id,
    COUNT(*)                  AS total_orders,
    ROUND(SUM(gross_amount), 2) AS total_gross_amount,
    ROUND(SUM(discount), 2)     AS total_discount,
    ROUND(SUM(net_sales), 2)    AS total_net_sales
FROM sales
WHERE run_id = (SELECT run_id FROM etl_run_log WHERE run_status IN ('success', 'partial_success') ORDER BY start_time DESC LIMIT 1)
GROUP BY run_id;

-- Q2: Daily net sales grouped by order_date
SELECT
    order_date,
    COUNT(*)                    AS order_count,
    SUM(quantity)               AS units_sold,
    ROUND(SUM(net_sales), 2)    AS daily_net_sales
FROM sales
GROUP BY order_date
ORDER BY order_date;

-- Q3: Sales by store and region
SELECT
    st.region,
    st.store_id,
    st.store_name,
    st.city,
    COUNT(s.order_id)           AS order_count,
    ROUND(SUM(s.net_sales), 2)  AS total_net_sales
FROM sales s
JOIN stores st ON s.store_id = st.store_id
GROUP BY st.region, st.store_id, st.store_name, st.city
ORDER BY total_net_sales DESC;

-- Q4: Sales by product category
SELECT
    p.category,
    COUNT(s.order_id)           AS order_count,
    SUM(s.quantity)             AS total_units,
    ROUND(SUM(s.net_sales), 2)  AS category_net_sales
FROM sales s
JOIN products p ON s.product_id = p.product_id
GROUP BY p.category
ORDER BY category_net_sales DESC;

-- Q5: Top five products by net sales
SELECT
    p.product_id,
    p.product_name,
    p.category,
    SUM(s.quantity)             AS total_units,
    ROUND(SUM(s.net_sales), 2)  AS product_net_sales
FROM sales s
JOIN products p ON s.product_id = p.product_id
GROUP BY p.product_id, p.product_name, p.category
ORDER BY product_net_sales DESC
LIMIT 5;

-- Q6: Orders with missing customer, product, or store references (should be 0)
SELECT
    s.order_id,
    s.customer_id,
    s.product_id,
    s.store_id,
    CASE
        WHEN c.customer_id IS NULL THEN 'MISSING_CUSTOMER'
        WHEN p.product_id  IS NULL THEN 'MISSING_PRODUCT'
        WHEN st.store_id   IS NULL THEN 'MISSING_STORE'
    END AS issue_type
FROM sales s
LEFT JOIN customers c ON s.customer_id = c.customer_id
LEFT JOIN products  p ON s.product_id  = p.product_id
LEFT JOIN stores   st ON s.store_id    = st.store_id
WHERE c.customer_id IS NULL
   OR p.product_id  IS NULL
   OR st.store_id   IS NULL;

-- Q7: Duplicate order_id values in staging or target data (should be 0 in sales)
SELECT 'sales' AS table_name, order_id, COUNT(*) AS dup_count
FROM sales
GROUP BY order_id
HAVING COUNT(*) > 1
UNION ALL
SELECT 'stg_sales' AS table_name, order_id, COUNT(*) AS dup_count
FROM stg_sales
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Q8: Rejected-record count grouped by rejection_reason
SELECT
    rejection_reason,
    COUNT(*) AS rejected_count
FROM rejected_records
GROUP BY rejection_reason
ORDER BY rejected_count DESC;

-- Q9: Pipeline runs grouped by status
SELECT
    run_status,
    COUNT(*) AS run_count,
    ROUND(AVG(duration_seconds), 3) AS avg_duration_sec
FROM etl_run_log
GROUP BY run_status
ORDER BY run_count DESC;

-- Q10: Compare source, valid, rejected, and loaded counts for each run_id
SELECT
    run_id,
    batch_name,
    run_status,
    source_row_count,
    valid_row_count,
    rejected_row_count,
    loaded_row_count,
    skipped_row_count,
    (valid_row_count + rejected_row_count) AS checked_total,
    (source_row_count - (valid_row_count + rejected_row_count)) AS source_diff,
    (valid_row_count - (loaded_row_count + skipped_row_count)) AS load_diff,
    error_details
FROM etl_run_log
ORDER BY start_time;
