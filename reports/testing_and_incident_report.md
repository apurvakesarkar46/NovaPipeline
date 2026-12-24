# NovaMart ETL Pipeline - Testing & Live Incident Verification Report

- **Generated On:** 2026-12-24 06:18:59
- **Execution Mode:** `sqlite` (primary warehouse DDL targets MySQL `NovaMart_ETL_DB`)
- **Final Target `sales` Row Count:** `59` unique orders (0 duplicates)
- **Source vs Warehouse `net_sales` Check (INC-07):** Source = `211,329.80`, Warehouse = `211,329.80`, Discrepancy = `0.00` (**PASS**)

## Test Execution Matrix

| Test Scenario | Run ID | Status | Source | Valid | Rejected | Loaded | Skipped | Evidence |
|---|---|---|---|---|---|---|---|---|
| T1 - Batch 1 Initial Load (Valid + Bad Rows) | `RUN_BATCH_01_20261224_061858_68342B` | **partial_success** | 50 | 37 | 13 | 37 | 0 | sales table rows=37 |
| T2 - Duplicate Delivery Re-run (INC-03) | `RUN_BATCH_01_RERUN_20261224_061859_9BCEA0` | **partial_success** | 50 | 37 | 13 | 0 | 37 | rows before=37, after=37 (0 dupes) |
| T3 - Incremental Batch 2 Load (Work Order J) | `RUN_BATCH_02_20261224_061859_C284CC` | **partial_success** | 35 | 32 | 3 | 22 | 10 | rows increased 37 -> 59 (+22 new, 10 skipped) |
| T4 - Missing Required Column (INC-01) | `RUN_INC01_MISSING_COL_20261224_061859_5C0A12` | **failed** | 0 | 0 | 0 | 0 | 0 | Controlled SchemaValidationError logged cleanly |
| T5 - Empty / Header-Only File (INC-09) | `RUN_INC09_EMPTY_FILE_20261224_061859_E074E4` | **failed** | 0 | 0 | 0 | 0 | 0 | Controlled EmptyInputError logged cleanly |
| T6 - Database Unavailable (INC-05 & INC-10) | `RUN_INC05_DB_DOWN_20261224_061859_F2E0A6` | **failed** | 50 | 37 | 13 | 0 | 0 | Logged to CSV audit log even while MySQL unreachable |
| T7 - Partial Load & Safe Recovery (INC-06) | `RUN_INC06_PARTIAL_LOAD_20261224_061859_EA3D51` | **failed** | 35 | 32 | 3 | 0 | 0 | staged_at_crash=10, recovered=10, final_rows=59 (0 dupes) |

## Live Incident Card Coverage (INC-01 to INC-10)

| ID | Incident | Detection / Handling | Test Status |
|---|---|---|---|
| INC-01 | Missing field (`discount` dropped) | `check_required_columns()` raises `SchemaValidationError` | **PASS** (T4) |
| INC-02 | Wrong data type (`quantity='three'`) | `_parse_positive_int()` rejects row with `INVALID_QUANTITY` | **PASS** (T1) |
| INC-03 | Duplicate delivery (Batch 1 rerun) | Incremental check + `PRIMARY KEY (order_id)` upsert skips all existing | **PASS** (T2) |
| INC-04 | Broken reference (`PROD999` / `CUST999` / `STR999`) | Master lookup flags `UNKNOWN_*_ID` & inactive product flagged | **PASS** (T1, T3) |
| INC-05 | Database unavailable (MySQL stopped) | `DatabaseConnectionError` caught cleanly with clear host/port message | **PASS** (T6) |
| INC-06 | Partial load crash mid-batch | Staged in `stg_sales`, recovered via `--recover-staging` with 0 dupes | **PASS** (T7) |
| INC-07 | Incorrect totals discrepancy | Automated check compares cleaned source sum vs SQL `SUM(net_sales)` | **PASS** (diff=0.00) |
| INC-08 | Invalid date (`2026-13-45`, `not-a-date`) | Strict `datetime.strptime()` rejects with `INVALID_ORDER_DATE` | **PASS** (T1, T3) |
| INC-09 | Empty / header-only input file | `EmptyInputError` triggered under configurable `empty_file_policy` | **PASS** (T5) |
| INC-10 | Logging gap on failures | Dual DB + CSV `etl_run_log.csv` logs every failure even when DB down | **PASS** (T4, T5, T6) |
