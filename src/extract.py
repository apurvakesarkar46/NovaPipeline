"""Data extraction and source profiling module.

Member 1: Apurva (Work Order A - Extract and Profile; INC-01 & INC-09 guards)
Reads sales_orders, customers, products, and stores CSVs as strings so no
malformed values are silently coerced before validation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .config_loader import resolve_path


class SchemaValidationError(ValueError):
    """Raised when a required source column is missing (e.g., INC-01)."""


class EmptyInputError(ValueError):
    """Raised when a source file is empty or header-only (e.g., INC-09)."""


def _read_csv_raw(file_path: Path, dataset_name: str, empty_policy: str = "fail") -> pd.DataFrame:
    """Read CSV preserving raw text values and detect empty inputs cleanly."""
    if not file_path.exists():
        raise FileNotFoundError(f"[{dataset_name}] Source file not found: {file_path}")

    if file_path.stat().st_size == 0:
        msg = f"[{dataset_name}] Empty input file (0 bytes): {file_path}"
        if empty_policy == "fail":
            raise EmptyInputError(msg)
        print(f"WARNING: {msg}")
        return pd.DataFrame()

    df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
    df.columns = [str(c).strip().lower() for c in df.columns]

    if df.empty:
        msg = f"[{dataset_name}] Header-only or empty CSV (0 data rows): {file_path}"
        if empty_policy == "fail":
            raise EmptyInputError(msg)
        print(f"WARNING: {msg}")

    return df


def check_required_columns(df: pd.DataFrame, required_cols: list[str], dataset_name: str) -> None:
    """Raise SchemaValidationError if any mandatory column is missing."""
    req_norm = [c.strip().lower() for c in required_cols]
    missing = [c for c in req_norm if c not in df.columns]
    if missing:
        raise SchemaValidationError(
            f"[{dataset_name}] Schema error (INC-01): missing required column(s): {missing}. "
            f"Found columns: {list(df.columns)}"
        )


def profile_dataframe(df: pd.DataFrame, dataset_name: str, source_file: str) -> dict[str, Any]:
    """Compute profiling metrics for a single incoming dataset."""
    null_counts = {}
    for col in df.columns:
        null_counts[col] = int((df[col].astype(str).str.strip() == "").sum())
    total_nulls = sum(null_counts.values())
    duplicate_rows = int(df.duplicated().sum()) if not df.empty else 0

    return {
        "dataset": dataset_name,
        "source_file": source_file,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": ", ".join(df.columns),
        "dtypes": ", ".join(f"{c}:{str(t)}" for c, t in df.dtypes.items()),
        "total_null_or_blank": total_nulls,
        "null_breakdown": str(null_counts),
        "exact_duplicate_rows": duplicate_rows,
        "sample_record": df.head(1).to_dict(orient="records")[0] if not df.empty else {},
    }


def extract_data(
    cfg: dict[str, Any],
    sales_file_override: str | None = None,
    save_profile: bool = True,
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Extract all four CSV datasets, verify schema, and save profiling summary.

    Returns:
        (datasets_dict, profile_df)
    """
    paths = cfg["paths"]
    val_cfg = cfg["validation"]
    empty_policy = val_cfg.get("empty_file_policy", "fail")

    sales_path = resolve_path(cfg, sales_file_override or paths["sales_orders"])
    file_map = {
        "customers": (resolve_path(cfg, paths["customers"]), val_cfg["required_customer_columns"]),
        "products": (resolve_path(cfg, paths["products"]), val_cfg["required_product_columns"]),
        "stores": (resolve_path(cfg, paths["stores"]), val_cfg["required_store_columns"]),
        "sales_orders": (sales_path, val_cfg["required_sales_columns"]),
    }

    datasets: dict[str, pd.DataFrame] = {}
    profiles: list[dict[str, Any]] = []
    txt_lines: list[str] = [
        "=" * 78,
        "NOVAMART ETL PIPELINE - SOURCE DATA PROFILING SUMMARY (Work Order A)",
        "=" * 78,
    ]

    for name, (fpath, req_cols) in file_map.items():
        df = _read_csv_raw(fpath, name, empty_policy=empty_policy)
        check_required_columns(df, req_cols, name)
        datasets[name] = df

        prof = profile_dataframe(df, name, str(fpath.name))
        profiles.append(prof)

        txt_lines.extend([
            f"\nDataset      : {name} ({fpath.name})",
            f"Rows x Cols  : {prof['row_count']} x {prof['column_count']}",
            f"Columns      : {prof['columns']}",
            f"Raw Dtypes   : {prof['dtypes']}",
            f"Null/Blanks  : {prof['total_null_or_blank']} -> {prof['null_breakdown']}",
            f"Exact Dupes  : {prof['exact_duplicate_rows']}",
            f"Sample Row   : {prof['sample_record']}",
        ])

    profile_df = pd.DataFrame(
        [{k: v for k, v in p.items() if k != "sample_record"} for p in profiles]
    )

    if save_profile:
        reports_dir = resolve_path(cfg, paths["reports_dir"])
        reports_dir.mkdir(parents=True, exist_ok=True)
        profile_df.to_csv(reports_dir / "source_profiling_summary.csv", index=False)
        with open(reports_dir / "source_profiling_summary.txt", "w", encoding="utf-8") as fh:
            fh.write("\n".join(txt_lines) + "\n")

    return datasets, profile_df
