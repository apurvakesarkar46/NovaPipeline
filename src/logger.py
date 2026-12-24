"""Pipeline audit logging module (guarantees DB + CSV run audit log).

Member 4: Juved MahammadRafik Attar (Zaid) (Work Orders E & L; fixes INC-10 Logging gap)
Writes every run lifecycle event to BOTH the database etl_run_log table
(when reachable) AND reports/etl_run_log.csv + reports/pipeline_run_summary.csv
so failures are never lost even when MySQL is offline.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

RUN_LOG_COLUMNS = [
    "run_id",
    "batch_name",
    "source_file",
    "start_time",
    "end_time",
    "duration_seconds",
    "run_status",
    "source_row_count",
    "valid_row_count",
    "rejected_row_count",
    "loaded_row_count",
    "skipped_row_count",
    "error_details",
]


def generate_run_id(batch_name: str) -> str:
    """Create a unique, human-readable run_id."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:6].upper()
    slug = batch_name.upper().replace(" ", "_")
    return f"RUN_{slug}_{ts}_{suffix}"


def _upsert_csv_log(csv_path: Path, row: dict[str, Any]) -> None:
    """Upsert a run record into a CSV audit file keyed by run_id."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if csv_path.exists() and csv_path.stat().st_size > 0:
        df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
        df = df[df["run_id"] != row["run_id"]].copy()
        new_df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    else:
        new_df = pd.DataFrame([row], columns=RUN_LOG_COLUMNS)
    new_df.to_csv(csv_path, index=False)


def log_run(
    conn: Any,
    engine: str,
    reports_dir: Path,
    run_id: str,
    batch_name: str,
    source_file: str,
    start_dt: datetime,
    end_dt: datetime | None,
    run_status: str,
    source_count: int,
    valid_count: int,
    rejected_count: int,
    loaded_count: int,
    skipped_count: int = 0,
    error_details: str = "",
) -> dict[str, Any]:
    """Record a pipeline run status in both DB etl_run_log and CSV audit reports."""
    start_str = start_dt.strftime("%Y-%m-%d %H:%M:%S")
    end_str = end_dt.strftime("%Y-%m-%d %H:%M:%S") if end_dt else ""
    duration_sec = round((end_dt - start_dt).total_seconds(), 3) if end_dt else None

    record = {
        "run_id": run_id,
        "batch_name": batch_name,
        "source_file": source_file,
        "start_time": start_str,
        "end_time": end_str,
        "duration_seconds": duration_sec if duration_sec is not None else "",
        "run_status": run_status,
        "source_row_count": int(source_count),
        "valid_row_count": int(valid_count),
        "rejected_row_count": int(rejected_count),
        "loaded_row_count": int(loaded_count),
        "skipped_row_count": int(skipped_count),
        "error_details": error_details or "",
    }

    # Always write CSV logs first so INC-10 never drops failure info
    _upsert_csv_log(reports_dir / "etl_run_log.csv", record)
    summary_record = {
        "run_id": run_id,
        "batch_name": batch_name,
        "start_time": start_str,
        "end_time": end_str,
        "duration_seconds": duration_sec if duration_sec is not None else "",
        "status": run_status,
        "source_count": int(source_count),
        "inserted_or_updated_count": int(loaded_count),
        "skipped_existing_count": int(skipped_count),
        "rejected_count": int(rejected_count),
        "error_details": error_details or "",
    }
    _upsert_csv_log(reports_dir / "pipeline_run_summary.csv", summary_record)

    # Also persist to warehouse table when DB connection is available
    if conn is not None:
        ph = "%s" if engine == "mysql" else "?"
        cur = conn.cursor()
        if engine == "mysql":
            sql = (
                "INSERT INTO etl_run_log "
                "(run_id, batch_name, source_file, start_time, end_time, duration_seconds, "
                "run_status, source_row_count, valid_row_count, rejected_row_count, "
                "loaded_row_count, skipped_row_count, error_details) "
                f"VALUES ({', '.join([ph] * 13)}) "
                "ON DUPLICATE KEY UPDATE "
                "end_time=VALUES(end_time), duration_seconds=VALUES(duration_seconds), "
                "run_status=VALUES(run_status), source_row_count=VALUES(source_row_count), "
                "valid_row_count=VALUES(valid_row_count), rejected_row_count=VALUES(rejected_row_count), "
                "loaded_row_count=VALUES(loaded_row_count), skipped_row_count=VALUES(skipped_row_count), "
                "error_details=VALUES(error_details)"
            )
        else:
            sql = (
                "INSERT INTO etl_run_log "
                "(run_id, batch_name, source_file, start_time, end_time, duration_seconds, "
                "run_status, source_row_count, valid_row_count, rejected_row_count, "
                "loaded_row_count, skipped_row_count, error_details) "
                f"VALUES ({', '.join([ph] * 13)}) "
                "ON CONFLICT(run_id) DO UPDATE SET "
                "end_time=excluded.end_time, duration_seconds=excluded.duration_seconds, "
                "run_status=excluded.run_status, source_row_count=excluded.source_row_count, "
                "valid_row_count=excluded.valid_row_count, rejected_row_count=excluded.rejected_row_count, "
                "loaded_row_count=excluded.loaded_row_count, skipped_row_count=excluded.skipped_row_count, "
                "error_details=excluded.error_details"
            )
        try:
            cur.execute(
                sql,
                (
                    run_id,
                    batch_name,
                    source_file,
                    start_str,
                    end_str or None,
                    duration_sec,
                    run_status,
                    int(source_count),
                    int(valid_count),
                    int(rejected_count),
                    int(loaded_count),
                    int(skipped_count),
                    error_details or None,
                ),
            )
            conn.commit()
        finally:
            cur.close()

    return record
