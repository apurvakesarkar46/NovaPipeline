"""Data Quality Scorecard generator.

Member 2: Anmol (Work Order K - Add a Data Quality Scorecard)
Computes total rows, valid rows, rejected rows, duplicates, missing mandatory
values, and percentage of valid records, saving to CSV.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


def build_data_quality_scorecard(
    run_id: str,
    batch_name: str,
    metrics: dict[str, Any],
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Create a structured scorecard dictionary and optionally write it to CSV."""
    scorecard = {
        "run_id": run_id,
        "batch_name": batch_name,
        "total_rows": int(metrics["total_rows"]),
        "valid_rows": int(metrics["valid_rows"]),
        "rejected_rows": int(metrics["rejected_rows"]),
        "duplicate_rows": int(metrics["duplicate_rows"]),
        "missing_mandatory_values": int(metrics["missing_mandatory_values"]),
        "valid_pct": round(float(metrics["valid_pct"]), 2),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([scorecard]).to_csv(output_path, index=False)

    return scorecard
