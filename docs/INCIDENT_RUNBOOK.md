# Live Incident Troubleshooting Runbook (`INC-01` to `INC-10`)

Quick-reference guide for live evaluator failure injections during the Day 04 Hackathon.

| ID | Injected Failure | Reproduce Command | What Happens | Fix & Verification |
|---|---|---|---|---|
| **INC-01** | Missing `discount` column | `python3 -m src.main --sales-file data/raw/sales_orders_missing_discount.csv --batch-name INC01_DEMO` | `SchemaValidationError` logged cleanly to `etl_run_log.csv` with missing column list. | Restore `discount` column in source file and re-run `BATCH_01`. |
| **INC-02** | Text in `quantity` (`'three'`) | Included in `data/raw/sales_orders.csv` row 46 (`ORD1043`). | Quarantined with `INVALID_QUANTITY` — valid rows still load! | Fix source row to numeric whole number and re-run. |
| **INC-03** | Duplicate file delivery | Re-run `BATCH_01` twice. | Incremental check skips all 37 existing `order_id`s (`loaded=0, skipped=37`). | Verify `SELECT order_id, COUNT(*) FROM sales GROUP BY order_id HAVING COUNT(*)>1;` returns 0 rows. |
| **INC-04** | Broken `product_id` ref (`PROD999`) | Included in Batch 1 (`ORD1039`) & Batch 2 (`ORD2023`). | Quarantined with `UNKNOWN_PRODUCT_ID`; inactive products flagged with `INACTIVE_PRODUCT_FLAGGED_FOR_REVIEW`. | Add missing product to `products.csv` or correct source ID. |
| **INC-05** | MySQL stopped / bad credentials | `python3 -m src.main --host 127.0.0.1 --port 3399 --batch-name INC05_DEMO` (or stop MySQL service). | `DatabaseConnectionError` logged clearly to `reports/etl_run_log.csv`. | Start MySQL service / verify `MYSQL_PASSWORD`, then re-run batch. |
| **INC-06** | Partial load stops mid-batch | `python3 -m src.main --sales-file data/raw/sales_orders_batch2.csv --full-reload --simulate-partial-fail --fail-after 10` | Crash after staging 10 rows in `stg_sales`; `failed` logged cleanly. | Run `python3 -m src.main --recover-staging`, then verify `stg_sales` = 0 and no duplicate `order_id`s. |
| **INC-07** | Source vs warehouse totals mismatch | Check `scripts/run_failure_tests.py` output. | Compares deduplicated cleaned source sum against `SELECT SUM(net_sales) FROM sales`. | Confirm discrepancy is `0.00` (₹211,329.80 = ₹211,329.80). |
| **INC-08** | Invalid date (`2026-13-45`) | Included in Batch 1 (`ORD1048`) & Batch 2 (`ORD2025`). | Strict `strptime` catches invalid calendar date -> `INVALID_ORDER_DATE`. | Correct source date to valid `YYYY-MM-DD` and re-run. |
| **INC-09** | Empty / header-only CSV | `python3 -m src.main --sales-file data/raw/sales_orders_empty.csv --batch-name INC09_DEMO` | Controlled `EmptyInputError` logged cleanly (`empty_file_policy="fail"`). | Set `"empty_file_policy": "warn"` if business wants warning-only, or resend file. |
| **INC-10** | Logging gap on run failure | Trigger `INC-01`, `INC-05`, or `INC-09`. | Dual DB + CSV `etl_run_log.csv` captures every failure with `run_id`, status, duration & error message. | Inspect `reports/etl_run_log.csv` and `reports/pipeline_run_summary.csv`. |
