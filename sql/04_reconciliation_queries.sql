-- ============================================================================
-- NovaMart ETL - Post-Load Reconciliation & Data Integrity Checks
-- Member 4: Juved MahammadRafik Attar (Zaid) (Work Orders F & M)
-- ============================================================================

USE NovaMart_ETL_DB;

-- 1. Verify non-negative net_sales and valid discount bounds
SELECT COUNT(*) AS invalid_totals_count
FROM sales
WHERE net_sales < 0
   OR discount < 0
   OR discount > gross_amount
   OR ABS(net_sales - ((quantity * unit_price) - discount)) > 0.01;

-- 2. Verify positive quantities and unit prices
SELECT COUNT(*) AS invalid_qty_or_price_count
FROM sales
WHERE quantity <= 0 OR unit_price <= 0;

-- 3. Verify no duplicate order_ids exist in target sales table
SELECT COUNT(*) AS duplicate_order_id_groups
FROM (
    SELECT order_id
    FROM sales
    GROUP BY order_id
    HAVING COUNT(*) > 1
) t;

-- 4. Verify inactive products were never silently loaded
SELECT COUNT(*) AS inactive_product_orders
FROM sales s
JOIN products p ON s.product_id = p.product_id
WHERE p.active_flag = 0;

-- 5. Grand warehouse KPI reconciliation snapshot
SELECT
    (SELECT COUNT(*) FROM customers) AS total_customers,
    (SELECT COUNT(*) FROM products)  AS total_products,
    (SELECT COUNT(*) FROM stores)    AS total_stores,
    (SELECT COUNT(*) FROM sales)     AS total_sales_orders,
    (SELECT ROUND(COALESCE(SUM(net_sales), 0), 2) FROM sales) AS total_warehouse_net_sales,
    (SELECT COUNT(*) FROM rejected_records) AS total_rejected_records,
    (SELECT COUNT(*) FROM etl_run_log)      AS total_pipeline_runs;
