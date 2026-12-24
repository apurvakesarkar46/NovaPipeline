# NovaMart Automated ETL Pipeline — Model Hackathon Day 04

**Team Name:** Team C  
**GitHub Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`  
**Team Members:** Apurva Kesarkar (Lead), Anmol Janamatti, Adarsh Hajgulkar, Juved MahammadRafik Attar (Zaid), Shravan Bucche  
**Target Warehouse:** MySQL (`NovaMart_ETL_DB`) with optional offline SQLite dry-run mode (`--db-mode sqlite`)

---

## 1. Problem Overview

NovaMart receives daily retail sales files from its website, mobile app, and physical stores. This project delivers a reliable, idempotent, auditable automated ETL pipeline that:

- **Extracts & profiles** four CSV source files (`sales_orders.csv`, `customers.csv`, `products.csv`, `stores.csv`) with 30–50 realistic rows each.
- **Validates & quarantines** bad records (missing/duplicate `order_id`, invalid dates, text/non-positive quantities, negative/excessive discounts, broken references, and inactive products) with exact `rejection_reason`s.
- **Cleans, standardises & transforms** column names, whitespace, city/category casing, dates, numeric types, master joins, `gross_amount`, and `net_sales`.
- **Loads safely into MySQL (`NovaMart_ETL_DB`)** using keys, foreign keys, `CHECK` constraints, `stg_sales` staging, and `ON DUPLICATE KEY UPDATE` upserts.
- **Tracks every run** in BOTH `etl_run_log` (DB) and `reports/etl_run_log.csv` so failures are logged even if MySQL is down.
- **Supports incremental loads** (`sales_orders_batch2.csv`) and **safe partial-load recovery** (`--recover-staging`).
- **Covers all 10 Live Incident Cards (`INC-01` to `INC-10`)** and all **10 required SQL checks**.

---

## 2. Pipeline Architecture

![NovaMart ETL Architecture](diagrams/novamart_etl_architecture.png)

Mermaid source: [`diagrams/novamart_etl_workflow.mmd`](diagrams/novamart_etl_workflow.mmd)

---

## 3. Team Work Distribution

| Member | Zip Package | Owned Modules & Deliverables | PDF Work Orders |
|---|---|---|---|
| **Apurva** (Lead / Repo Owner) | `member1_apurva.zip` | JSON config (no hardcoded passwords), raw datasets (Batch 1, Batch 2, INC-01, INC-09), extraction/profiling, `main.py` orchestrator | **A, H, I**, `INC-01`, `INC-09`, `INC-10` |
| **Anmol** | `member2_anmol.zip` | Business-rule validation & quarantine, standardisation & transformation, Data Quality Scorecard | **B, C, K**, `INC-02`, `INC-04`, `INC-08` |
| **Adarsh** | `member3_adarsh.zip` | MySQL DDL (`NovaMart_ETL_DB`), `stg_sales` upsert SQL, DB connector, incremental loader, crash recovery utility, setup scripts | **D, E, G, J**, `INC-03`, `INC-05`, `INC-06` |
| **Juved (Zaid)** | `member4_juved_zaid.zip` | Dual DB+CSV audit logger, reconciliation engine, all 10 SQL checks, automated failure-injection test suite, testing report | **F, L, M**, Sec 7 SQL, `INC-01`–`INC-10` |
| **Shravan** | `member5_shravan.zip` | Architecture diagram, 5 PNG dashboard/evidence screenshots, Project Report, Demo Script, Incident Runbook, Excel tracker, `README.md` | Sec 8 Deliverables |

---

## 4. Folder Structure

```text
team-c-novamart-etl-day04/
├── config/                    # pipeline_config.json & pipeline_config.example.json (no real passwords!)
├── data/
│   ├── raw/                   # 40 customers, 35 products, 30 stores, 50 Batch1, 35 Batch2, INC-01, INC-09
│   ├── processed/             # valid & cleaned sales CSV outputs
│   └── rejected/              # quarantined rows with rejection_reason
├── sql/                       # MySQL DDL, staging upsert, 10 business queries, reconciliation SQL
├── src/                       # Modular Python ETL package (config, extract, validate, transform, db, load, recovery, logger, reconcile, scorecard, visualize, main)
├── scripts/                   # setup_mysql.sh / .bat & run_failure_tests.py
├── reports/                   # Profiling, scorecards, run log, reconciliation, validation, SQL results, Excel tracker
├── diagrams/                  # Architecture PNG & Mermaid .mmd
├── screenshots/               # 5 real generated dashboard & evidence PNGs
└── docs/                      # Project Report, Incident Runbook, Demo Script, 5 contribution reports
```

---

## 5. Setup Instructions

### Prerequisites
- Python 3.10+ (tested on Python 3.12)
- MySQL Server 8.0+ (or MariaDB 10.6+)
- Git

### Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Configure MySQL Database (`NovaMart_ETL_DB`)
Do **not** commit real passwords into GitHub! Pass credentials via environment variable:

**Linux / macOS:**
```bash
export MYSQL_HOST="localhost"
export MYSQL_PORT="3306"
export MYSQL_USER="root"
export MYSQL_PASSWORD="your_mysql_password"
bash scripts/setup_mysql.sh
```

**Windows (PowerShell):**
```powershell
$env:MYSQL_HOST="localhost"
$env:MYSQL_USER="root"
$env:MYSQL_PASSWORD="your_mysql_password"
.\scripts\setup_mysql.bat
```

---

## 6. Execution Commands

### A. Run Batch 1 (Primary MySQL Mode)
```bash
python3 -m src.main --sales-file data/raw/sales_orders.csv --batch-name BATCH_01
```

### B. Re-Run Same Batch 1 (Duplicate Delivery Proof — INC-03)
```bash
python3 -m src.main --sales-file data/raw/sales_orders.csv --batch-name BATCH_01_RERUN
```
Expected: `loaded=0 | skipped=37` (zero duplicate rows created!).

### C. Run Incremental Batch 2 (Work Order J)
```bash
python3 -m src.main --sales-file data/raw/sales_orders_batch2.csv --batch-name BATCH_02
```
Expected: `source=35 | valid=32 | rejected=3 | loaded=22 | skipped=10` (total warehouse rows: `37 -> 59`).

### D. Failure & Recovery Demonstrations
```bash
# INC-01: Missing required 'discount' column
python3 -m src.main --sales-file data/raw/sales_orders_missing_discount.csv --batch-name INC01_MISSING_COL

# INC-09: Empty header-only file
python3 -m src.main --sales-file data/raw/sales_orders_empty.csv --batch-name INC09_EMPTY_FILE

# INC-05: MySQL unavailable test (use unreachable port or stop MySQL service)
python3 -m src.main --host 127.0.0.1 --port 3399 --batch-name INC05_DB_DOWN

# INC-06: Simulate partial load crash after 10 rows in stg_sales, then recover cleanly
python3 -m src.main --sales-file data/raw/sales_orders_batch2.csv --batch-name INC06_PARTIAL_LOAD --full-reload --simulate-partial-fail --fail-after 10
python3 -m src.main --recover-staging
```

### E. Automated Full Verification Suite (Offline SQLite Dry-Run Mode)
```bash
python3 scripts/run_failure_tests.py --db-mode sqlite --reset-sqlite
python3 src/visualize.py sqlite
```

---

## 7. Verified Test Results Summary

| Scenario | Status | Source | Valid | Rejected | Loaded | Skipped |
|---|---|---:|---:|---:|---:|---:|
| Batch 1 Initial Load | `partial_success` | 50 | 37 | 13 | 37 | 0 |
| Batch 1 Duplicate Re-run (`INC-03`) | `partial_success` | 50 | 37 | 13 | 0 | 37 |
| Incremental Batch 2 | `partial_success` | 35 | 32 | 3 | 22 | 10 |
| Missing `discount` Column (`INC-01`) | `failed` | 0 | 0 | 0 | 0 | 0 |
| Empty Header-Only File (`INC-09`) | `failed` | 0 | 0 | 0 | 0 | 0 |
| MySQL Unavailable (`INC-05` & `INC-10`) | `failed` | 50 | 37 | 13 | 0 | 0 |
| Partial Load + Recovery (`INC-06`) | `failed` -> recovered | 35 | 32 | 3 | 10 staged -> merged | 0 dupes |

- **Final Unique Orders in `sales`:** `59`
- **Total Net Sales (`INC-07` Check):** Source = `₹211,329.80` | Warehouse = `₹211,329.80` | Discrepancy = `₹0.00`
- **Post-Load SQL Validation Checks:** `6/6 PASS`

---

## 8. Key Outputs & Visual Evidence

- **Data Quality Scorecard:** [`screenshots/01_data_quality_scorecard.png`](screenshots/01_data_quality_scorecard.png)
- **Reconciliation & Run Status:** [`screenshots/02_reconciliation_and_runs.png`](screenshots/02_reconciliation_and_runs.png)
- **Sales Analytics Dashboard:** [`screenshots/03_sales_analytics_dashboard.png`](screenshots/03_sales_analytics_dashboard.png)
- **Rejection Reasons Chart:** [`screenshots/04_rejection_reasons.png`](screenshots/04_rejection_reasons.png)
- **Terminal Evidence Card:** [`screenshots/05_terminal_run_evidence.png`](screenshots/05_terminal_run_evidence.png)
- **Excel Submission Tracker:** [`reports/team_hackathon_tracker.xlsx`](reports/team_hackathon_tracker.xlsx)

---

## 9. Limitations & Future Enhancements

- Current ingestion reads local CSV batches; cloud object storage (S3/GCS/Azure Blob) and Airflow scheduling can be added in production.
- Inactive products are quarantined by default (`"allow_inactive_products": false`); a separate review queue UI could streamline manual approvals.
- Automated verification runs in `--db-mode sqlite` when no local MySQL daemon is attached, while production DDL/upsert scripts target MySQL 8.0+ (`NovaMart_ETL_DB`) natively.
