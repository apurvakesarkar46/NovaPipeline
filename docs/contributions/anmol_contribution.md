# Individual Contribution Report — Anmol Janamatti

- **Student Name:** Anmol Janamatti
- **Team Name:** Team C
- **Department:** CSE
- **HCL ID:** `HCLTFP2260369`
- **College ID:** `2JI23CS022`
- **GitHub Profile:** `https://github.com/anmol-janamatti`
- **Repository:** `https://github.com/apurvakesarkar46/team-c-novamart-etl-day04`
- **Role:** Data Quality Validation, Quarantine, Transformation & Scorecard
- **Assigned PDF Work Orders:** B (Validate & Quarantine), C (Transform & Standardise), K (Data Quality Scorecard), INC-02, INC-04, INC-08

## Files Delivered
- `src/validate.py`, `src/transform.py`, `src/scorecard.py`
- `data/processed/valid_sales_batch_01.csv`, `cleaned_sales_batch_01.csv`
- `data/processed/valid_sales_batch_02.csv`, `cleaned_sales_batch_02.csv`
- `data/rejected/rejected_records_batch_01.csv`, `rejected_records_batch_02.csv`
- `reports/source_profiling_summary.csv`, `source_profiling_summary.txt`
- `reports/data_quality_scorecard_batch_01.csv`, `data_quality_scorecard_batch_02.csv`

## Key Technical Contributions
- Implemented strict validation rules covering missing/duplicate `order_id`, invalid dates (`INC-08`), non-numeric/non-positive/decimal quantities (`INC-02`), price/discount bounds, broken master references (`INC-04`), and inactive product review flagging.
- Built text trimming, Title Case normalisation for cities/categories, type conversions, master joins, and `gross_amount` / `net_sales` calculations.
- Generated per-batch Data Quality Scorecards showing `74.00%` valid rate on Batch 1 (`37/50`) and `91.43%` valid rate on Batch 2 (`32/35`).
