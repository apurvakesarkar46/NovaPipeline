# Individual Contribution Report — Adarsh Hajgulkar

- **Student Name:** Adarsh Hajgulkar
- **Team Name:** Team C
- **Department:** CSE
- **HCL ID:** `HCLTFP2261496`
- **College ID:** `2JI23CS005`
- **GitHub Profile:** `https://github.com/AdArsH-ah`
- **Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`
- **Role:** MySQL Data Warehouse DDL, Incremental Loading & Crash Recovery
- **Assigned PDF Work Orders:** D (Create Warehouse), E (Load with Run Control), G (Recover & Re-run), J (Incremental Loading), INC-03, INC-05, INC-06

## Files Delivered
- `sql/01_create_database_and_tables.sql`
- `sql/02_staging_and_upsert.sql`
- `src/db.py`, `src/load.py`, `src/recovery.py`
- `scripts/setup_mysql.sh`, `scripts/setup_mysql.bat`

## Key Technical Contributions
- Designed the 8-table `NovaMart_ETL_DB` MySQL schema with primary keys, foreign keys, `UNIQUE` email constraints, `CHECK` bounds, and audit/quarantine tables.
- Built the two-phase `stg_sales` -> `sales` loader using `ON DUPLICATE KEY UPDATE` (MySQL) and `ON CONFLICT` (SQLite dry-run) so repeated runs create zero duplicates (`INC-03`).
- Implemented incremental loading skipping existing `order_id`s (Batch 2 loaded 22 new rows and skipped 10 previously loaded rows).
- Engineered `src/recovery.py` and `--simulate-partial-fail` to demonstrate and recover from mid-batch crashes (`INC-06`) cleanly.
