# Individual Contribution Report — Juved MahammadRafik Attar (Zaid)

- **Student Name:** Juved MahammadRafik Attar
- **Team Name:** Team C
- **Department:** CSE
- **HCL ID:** `HCLTFP2260366`
- **College ID:** `2JI23CS056`
- **GitHub Profile:** `https://github.com/zaid-as-w`
- **Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`
- **Role:** Audit Logging, SQL Business Checks, Reconciliation & Incident Testing
- **Assigned PDF Work Orders:** F (Reconcile & Monitor), L (Pipeline Run Summary), M (Post-Load Verification), Section 7 (10 SQL Checks), INC-01–INC-10 Verification

## Files Delivered
- `sql/03_business_and_validation_queries.sql`
- `sql/04_reconciliation_queries.sql`
- `src/logger.py`, `src/reconcile.py`
- `scripts/run_failure_tests.py`
- `reports/etl_run_log.csv`, `pipeline_run_summary.csv`, `reconciliation_report.csv`, `post_load_validation_report.csv`
- `reports/sql_query_results.txt`, `sql_query_results.csv`, `testing_and_incident_report.md`

## Key Technical Contributions
- Built dual DB + CSV audit logging eliminating `INC-10` logging gaps — verified by capturing `INC-05` MySQL unreachable errors directly to `etl_run_log.csv`.
- Automated all 10 required business and validation SQL checks and 6 post-load integrity assertions (`6/6 PASS`).
- Built the 7-scenario automated failure-injection test suite verifying duplicate suppression, incremental load, missing column guard, empty file guard, DB-down logging, partial-load recovery, and `INC-07` `net_sales` reconciliation (`₹0.00` discrepancy).
