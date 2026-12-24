# NovaPipeline Automated ETL Pipeline Development and Troubleshooting — Project Report

**Event:** Model Hackathon — Day 04 (Automated ETL Pipeline Development and Troubleshooting)  
**Team Name:** Team C (`Apurva`, `Anmol`, `Adarsh`, `Juved (Zaid)`, `Shravan`)  
**Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`  
**Target Warehouse:** MySQL (`NovaMart_ETL_DB`)

---

## 1. Executive Summary

NovaMart's newly deployed retail sales ETL pipeline had failed midway, leaving partial loads, unquarantined bad records, duplicate risks, and mismatched dashboard totals. Team C rebuilt the pipeline into a modular, configurable, idempotent, and fully audited end-to-end solution covering every War-Room Work Order (**A–M**), all **10 Live Incident Cards (INC-01–INC-10)**, and all **10 SQL verification/business checks**.

### Headline Results (Verified Execution)
- **Source Datasets Built:** `customers.csv` (40 rows), `products.csv` (35 rows, 3 inactive), `stores.csv` (30 rows), `sales_orders.csv` Batch 1 (50 rows), `sales_orders_batch2.csv` Batch 2 (35 rows).
- **Batch 1 Quality Rate:** `74.00%` (`37` valid loaded, `13` intentionally defective rows quarantined with explicit reasons).
- **Batch 2 Quality Rate:** `91.43%` (`32` valid: `22` new loaded, `10` already-loaded skipped; `3` defective rows quarantined).
- **Idempotency & Recovery Proof:** Re-running Batch 1 inserted `0` duplicates (`37` skipped). Recovering an injected 10-row partial-load crash in `stg_sales` merged safely with `0` duplicates.
- **Financial Reconciliation (INC-07):** Source `net_sales` = **₹211,329.80** vs Warehouse `SUM(net_sales)` = **₹211,329.80** (**Discrepancy = ₹0.00**).
- **Post-Load SQL Validation Checks:** **6 / 6 PASS** (0 broken FKs, 0 negative totals, 0 non-positive quantities, 0 duplicate `order_id`s, 0 inactive products loaded, 0 leftover rows in `stg_sales`).

---

## 2. Architecture & Design Decisions

1. **String-First Raw Extraction (`src/extract.py`):** Reading CSVs with `dtype=str` ensures malformed values like `'three'` or `'2026-13-45'` are never silently corrupted to `NaN` before validation can explain the exact error.
2. **Quarantine Instead of Drop (`src/validate.py`):** Invalid records are written to both `data/rejected/` CSVs and the `rejected_records` table with raw JSON payloads and semicolon-delimited `rejection_reason`s.
3. **Password-Free JSON Configuration (`config/pipeline_config.json`):** File paths, DB connection settings, thresholds, and batch metadata live outside Python code. Passwords use placeholders and resolve from environment variables (`${MYSQL_PASSWORD}`).
4. **Two-Phase Staging + Upsert Load (`src/load.py`, `src/recovery.py`):** Valid rows land in `stg_sales` first, then merge into `sales` using `PRIMARY KEY (order_id)` upsert (`ON DUPLICATE KEY UPDATE`). Crashed partial loads can be replayed via `--recover-staging` without creating duplicates.
5. **Dual DB + CSV Audit Logging (`src/logger.py`):** Every run writes to BOTH `etl_run_log` (DB) and `reports/etl_run_log.csv`. When MySQL is stopped (`INC-05`), the failure is still captured with timestamps and exact error details — eliminating `INC-10` logging gaps.

---

## 3. Data Warehouse Schema (`NovaMart_ETL_DB`)

| Table | Role | Key Constraints |
|---|---|---|
| `customers` | Cleaned customer master | `PK(customer_id)`, `UNIQUE(email)` |
| `products` | Cleaned product master | `PK(product_id)`, `CHECK(standard_price > 0)`, `CHECK(active_flag IN (0,1))` |
| `stores` | Cleaned store & online channels | `PK(store_id)` |
| `sales` | Final fact table | `PK(order_id)`, `FK`s to `customers`/`products`/`stores`/`etl_run_log`, `CHECK` bounds on qty/price/discount/net_sales |
| `stg_sales` | Recovery staging buffer | Indexed by `order_id` and `run_id` |
| `rejected_records` | Quarantine audit table | `AUTO_INCREMENT PK(reject_id)`, `FK(run_id)` |
| `etl_run_log` | Pipeline execution log | `PK(run_id)`, `ENUM` status |
| `data_quality_scorecard` | Batch DQ metrics | `AUTO_INCREMENT PK(scorecard_id)`, `FK(run_id)` |

---

## 4. Analytical Highlights (SQL Q2–Q5)

From the reconciled warehouse (`59` orders, `128` units sold, **₹211,329.80** net sales):
- **Top Region:** South (`₹103,119`), followed by West (`₹69,512`) and North (`₹26,525`).
- **Top Category:** Electronics, followed by Home & Kitchen and Footwear.
- **Top Product:** Portable SSD 1TB (`₹51,992`), followed by Mixer Grinder 750W (`₹17,200`) and Smart Fitness Band (`₹13,795`).

*(Full query output tables live in [`reports/sql_query_results.txt`](../reports/sql_query_results.txt) and visual dashboard in [`screenshots/03_sales_analytics_dashboard.png`](../screenshots/03_sales_analytics_dashboard.png).)*

---

## 5. War-Room Work Order Completion Matrix (A–M)

| Order | Requirement | Status | Primary File(s) |
|---|---|---|---|
| A | Extract & Profile | DONE | `src/extract.py`, `reports/source_profiling_summary.*` |
| B | Validate & Quarantine | DONE | `src/validate.py`, `data/rejected/*`, `rejected_records` |
| C | Transform & Standardise | DONE | `src/transform.py`, `data/processed/*` |
| D | Create Warehouse `NovaMart_ETL_DB` | DONE | `sql/01_create_database_and_tables.sql`, `src/db.py` |
| E | Load with Run Control | DONE | `src/load.py`, `src/logger.py` |
| F | Reconcile & Monitor | DONE | `src/reconcile.py`, `reports/reconciliation_report.csv` |
| G | Recover & Re-run | DONE | `src/recovery.py`, `sql/02_staging_and_upsert.sql` |
| H | Configurable Pipeline (JSON) | DONE | `config/pipeline_config.json`, `src/config_loader.py` |
| I | Reusable Pipeline Structure | DONE | `src/main.py` |
| J | Incremental Data Loading | DONE | `src/load.py`, `data/raw/sales_orders_batch2.csv` |
| K | Data Quality Scorecard | DONE | `src/scorecard.py`, `reports/data_quality_scorecard_*.csv` |
| L | Pipeline Run Summary | DONE | `src/logger.py`, `reports/pipeline_run_summary.csv` |
| M | Post-Load Verification | DONE | `src/reconcile.py`, `sql/04_reconciliation_queries.sql` |

---

## 6. Team Contributions

- **Apurva (Lead):** Project architecture, config management, source CSV datasets, extraction/profiling, `main.py` orchestrator.
- **Anmol:** Validation rules, quarantine pipeline, data standardisation, master joins, financial calculations, DQ scorecard.
- **Adarsh:** MySQL warehouse DDL, staging upsert SQL, DB connector, incremental load logic, crash recovery utility.
- **Juved (Zaid):** Dual audit logging, reconciliation engine, all 10 SQL checks, automated failure-injection test suite, test report.
- **Shravan:** Architecture diagram, 5 PNG dashboards/evidence screenshots, Project Report, Demo Script, Incident Runbook, Excel tracker, `README.md`.
