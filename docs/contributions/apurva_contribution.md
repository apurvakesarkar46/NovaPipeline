# Individual Contribution Report — Apurva Kesarkar (Team Lead)

- **Student Name:** Apurva Kesarkar
- **Team Name:** Team C
- **Department:** CSE
- **HCL ID:** `HCLTFP2260635`
- **College ID:** `2JI23CS025`
- **GitHub Profile:** `https://github.com/apurvakesarkar46`
- **Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`
- **Role:** Project Lead, Configuration, Source Data Generation & Orchestration
- **Assigned PDF Work Orders:** A (Extract & Profile), H (Configurable Pipeline), I (Reusable Pipeline Structure), INC-01, INC-09, INC-10

## Files Delivered
- `config/pipeline_config.json`, `config/pipeline_config.example.json`
- `data/raw/customers.csv` (40 rows), `products.csv` (35 rows), `stores.csv` (30 rows)
- `data/raw/sales_orders.csv` (50 rows), `sales_orders_batch2.csv` (35 rows)
- `data/raw/sales_orders_missing_discount.csv` (INC-01), `sales_orders_empty.csv` (INC-09)
- `src/__init__.py`, `src/config_loader.py`, `src/extract.py`, `src/main.py`
- `requirements.txt`, `.gitignore`

## Key Technical Contributions
- Built the password-free JSON configuration loader with `${ENV_VAR}` placeholder substitution so secrets are never committed to GitHub.
- Engineered raw CSV extraction using `dtype=str` so malformed data (`'three'`, `'2026-13-45'`) reaches validation intact.
- Implemented automated schema checks (`SchemaValidationError` for INC-01) and empty-file guards (`EmptyInputError` for INC-09).
- Orchestrated the 6-stage reusable pipeline in `src/main.py` with clean CLI overrides (`--sales-file`, `--batch-name`, `--recover-staging`, `--simulate-partial-fail`, `--db-mode`).
