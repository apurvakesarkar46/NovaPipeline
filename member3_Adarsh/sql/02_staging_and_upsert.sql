-- ============================================================================
-- NovaMart ETL - Idempotent Staging Merge / Upsert & Recovery Template
-- Member 3: Adarsh (Work Orders G & J - Recover, Re-run, Incremental Load)
-- ============================================================================

USE NovaMart_ETL_DB;

-- Safe merge from stg_sales into sales using PRIMARY KEY (order_id).
-- Guarantees repeated runs or partial-load recoveries NEVER create duplicates.
INSERT INTO sales (
    order_id, order_date, customer_id, product_id, store_id,
    quantity, unit_price, discount, gross_amount, net_sales, run_id
)
SELECT
    s.order_id, s.order_date, s.customer_id, s.product_id, s.store_id,
    s.quantity, s.unit_price, s.discount, s.gross_amount, s.net_sales, s.run_id
FROM stg_sales s
WHERE s.run_id = 'REPLACE_WITH_RUN_ID'
ON DUPLICATE KEY UPDATE
    order_date   = VALUES(order_date),
    customer_id  = VALUES(customer_id),
    product_id   = VALUES(product_id),
    store_id     = VALUES(store_id),
    quantity     = VALUES(quantity),
    unit_price   = VALUES(unit_price),
    discount     = VALUES(discount),
    gross_amount = VALUES(gross_amount),
    net_sales    = VALUES(net_sales),
    run_id       = VALUES(run_id),
    updated_at   = CURRENT_TIMESTAMP;

-- Clean up staging records for the completed run
DELETE FROM stg_sales WHERE run_id = 'REPLACE_WITH_RUN_ID';

-- Verify zero duplicate order_id values in target table
SELECT order_id, COUNT(*) AS occurrence_count
FROM sales
GROUP BY order_id
HAVING COUNT(*) > 1;
