"""Main orchestrator for the NovaMart Automated ETL Pipeline.

Member 1: Apurva (Work Order I - Reusable Pipeline Structure)
Coordinates reusable stages in order with full audit logging and error recovery:
    extract_data() -> validate_data() -> transform_data() -> load_data() -> log_run() -> reconcile_run()
"""

from __future__ import annotations

import argparse
import sys
import traceback
from datetime import datetime
from pathlib import Path

from .config_loader import ensure_runtime_dirs, load_config, resolve_path
from .db import DatabaseConnectionError, get_connection, init_schema
from .extract import EmptyInputError, SchemaValidationError, extract_data
from .load import load_master_data, load_sales_data, save_rejected_records, save_scorecard
from .logger import generate_run_id, log_run
from .reconcile import reconcile_and_report
from .recovery import recover_staging_records
from .scorecard import build_data_quality_scorecard
from .transform import transform_master_data, transform_sales_data
from .validate import validate_data


def run_pipeline(
    config_path: str | None = None,
    sales_file: str | None = None,
    batch_name: str | None = None,
    db_mode: str | None = None,
    incremental: bool | None = None,
    simulate_partial_fail: bool = False,
    fail_after_rows: int = 10,
    run_reconcile: bool = True,
    host_override: str | None = None,
    port_override: int | None = None,
) -> dict:
    """Execute one complete, auditable ETL pipeline run."""
    cfg = load_config(config_path)
    ensure_runtime_dirs(cfg)

    if batch_name:
        cfg["batch_name"] = batch_name
    if db_mode:
        cfg["database"]["engine"] = db_mode
    if host_override:
        cfg["database"]["host"] = host_override
    if port_override is not None:
        cfg["database"]["port"] = port_override
    if incremental is None:
        incremental = bool(cfg.get("load", {}).get("incremental", True))

    active_sales_file = sales_file or cfg["paths"]["sales_orders"]
    batch_label = cfg["batch_name"]
    run_id = generate_run_id(batch_label)
    start_dt = datetime.now()

    source_count = 0
    valid_count = 0
    rejected_count = 0
    loaded_count = 0
    skipped_count = 0
    run_status = "running"
    error_details = ""

    processed_dir = resolve_path(cfg, cfg["paths"]["processed_dir"])
    rejected_dir = resolve_path(cfg, cfg["paths"]["rejected_dir"])
    reports_dir = resolve_path(cfg, cfg["paths"]["reports_dir"])

    print(f"\n{'=' * 72}")
    print(f"Starting NovaMart ETL Run | run_id={run_id} | batch={batch_label}")
    print(f"Source File : {active_sales_file}")
    print(f"DB Engine   : {cfg['database']['engine']} | Incremental: {incremental}")
    print(f"{'=' * 72}")

    conn = None
    db_engine = cfg["database"]["engine"].lower()

    try:
        # 1. EXTRACT & PROFILE (Work Order A, INC-01, INC-09)
        print("[Stage 1/6] Extracting and profiling CSV source files...")
        raw_datasets, profile_df = extract_data(cfg, sales_file_override=active_sales_file, save_profile=True)
        source_count = len(raw_datasets["sales_orders"])
        print(f"  -> Extracted sales={source_count}, customers={len(raw_datasets['customers'])}, "
              f"products={len(raw_datasets['products'])}, stores={len(raw_datasets['stores'])}")

        # 2. TRANSFORM MASTER DATA FIRST (Work Order C)
        print("[Stage 2/6] Standardising master tables (customers, products, stores)...")
        master_clean = transform_master_data(raw_datasets)

        # 3. VALIDATE & QUARANTINE SALES (Work Order B, INC-02, INC-04, INC-08)
        print("[Stage 3/6] Validating business rules and quarantining bad records...")
        valid_df, rejected_df, metrics = validate_data(
            raw_datasets["sales_orders"],
            master_clean["customers"],
            master_clean["products"],
            master_clean["stores"],
            allow_inactive_products=bool(cfg["validation"].get("allow_inactive_products", False)),
        )
        valid_count = len(valid_df)
        rejected_count = len(rejected_df)

        batch_slug = batch_label.lower().replace(" ", "_")
        valid_df.to_csv(processed_dir / f"valid_sales_{batch_slug}.csv", index=False)
        rejected_df.to_csv(rejected_dir / f"rejected_records_{batch_slug}.csv", index=False)
        print(f"  -> Valid: {valid_count} | Rejected: {rejected_count} | "
              f"Duplicates: {metrics['duplicate_rows']} | Missing Mandatory: {metrics['missing_mandatory_values']}")

        # 4. TRANSFORM VALID SALES (Work Order C)
        print("[Stage 4/6] Transforming and enriching valid sales records...")
        cleaned_sales_df = transform_sales_data(
            valid_df,
            master_clean["customers"],
            master_clean["products"],
            master_clean["stores"],
        )
        cleaned_sales_df.to_csv(processed_dir / f"cleaned_sales_{batch_slug}.csv", index=False)
        print(f"  -> Cleaned sales rows ready: {len(cleaned_sales_df)} | "
              f"Total net_sales: {cleaned_sales_df['net_sales'].sum():,.2f}")

        # Build Data Quality Scorecard (Work Order K)
        scorecard = build_data_quality_scorecard(
            run_id=run_id,
            batch_name=batch_label,
            metrics=metrics,
            output_path=reports_dir / f"data_quality_scorecard_{batch_slug}.csv",
        )
        print(f"  -> Quality Scorecard: {scorecard['valid_pct']:.2f}% valid")

        # 5. CONNECT & LOAD INTO WAREHOUSE (Work Orders D, E, G, J, INC-05, INC-06)
        print("[Stage 5/6] Connecting to warehouse and loading with run control...")
        conn, db_engine = get_connection(cfg)
        init_schema(conn, db_engine)

        # Register run start in etl_run_log
        log_run(
            conn=conn,
            engine=db_engine,
            reports_dir=reports_dir,
            run_id=run_id,
            batch_name=batch_label,
            source_file=Path(active_sales_file).name,
            start_dt=start_dt,
            end_dt=None,
            run_status="running",
            source_count=source_count,
            valid_count=valid_count,
            rejected_count=rejected_count,
            loaded_count=0,
            skipped_count=0,
            error_details="",
        )

        # Load masters (idempotent upsert)
        load_master_data(conn, db_engine, master_clean)

        # Save rejected rows to warehouse quarantine table
        save_rejected_records(conn, db_engine, run_id, rejected_df)

        # Save data quality scorecard
        save_scorecard(conn, db_engine, scorecard)

        # Load sales via staging + upsert (supports partial-load simulation & recovery!)
        loaded_count, skipped_count = load_sales_data(
            conn=conn,
            engine=db_engine,
            run_id=run_id,
            sales_df=cleaned_sales_df,
            incremental=incremental,
            simulate_partial_fail=simulate_partial_fail,
            fail_after_rows=fail_after_rows,
        )

        # Determine final run status (Work Order F)
        if valid_count == 0 and rejected_count > 0:
            run_status = "failed"
            error_details = "All source records failed validation."
        elif rejected_count > 0:
            run_status = "partial_success"
            error_details = f"{rejected_count} record(s) quarantined; see rejected_records for reasons."
        else:
            run_status = "success"

        end_dt = datetime.now()
        log_run(
            conn=conn,
            engine=db_engine,
            reports_dir=reports_dir,
            run_id=run_id,
            batch_name=batch_label,
            source_file=Path(active_sales_file).name,
            start_dt=start_dt,
            end_dt=end_dt,
            run_status=run_status,
            source_count=source_count,
            valid_count=valid_count,
            rejected_count=rejected_count,
            loaded_count=loaded_count,
            skipped_count=skipped_count,
            error_details=error_details,
        )

        # 6. RECONCILE & VERIFY (Work Orders F, L, M)
        if run_reconcile:
            print("[Stage 6/6] Running reconciliation, SQL checks, and post-load validation...")
            reconcile_and_report(conn, db_engine, reports_dir)

        print(f"RUN COMPLETE | status={run_status} | source={source_count} | valid={valid_count} "
              f"| rejected={rejected_count} | loaded={loaded_count} | skipped={skipped_count}")

    except (SchemaValidationError, EmptyInputError, FileNotFoundError) as exc:
        run_status = "failed"
        error_details = f"{type(exc).__name__}: {exc}"
        end_dt = datetime.now()
        print(f"CONTROLLED VALIDATION FAILURE -> {error_details}")
        # Always log even when DB wasn't yet connected (fixes INC-10 logging gap!)
        if conn is None:
            try:
                conn, db_engine = get_connection(cfg)
                init_schema(conn, db_engine)
            except Exception:
                conn = None
        log_run(
            conn=conn,
            engine=db_engine,
            reports_dir=reports_dir,
            run_id=run_id,
            batch_name=batch_label,
            source_file=Path(active_sales_file).name,
            start_dt=start_dt,
            end_dt=end_dt,
            run_status=run_status,
            source_count=source_count,
            valid_count=valid_count,
            rejected_count=rejected_count,
            loaded_count=loaded_count,
            skipped_count=skipped_count,
            error_details=error_details,
        )

    except DatabaseConnectionError as exc:
        run_status = "failed"
        error_details = f"DatabaseConnectionError (INC-05): {exc}"
        end_dt = datetime.now()
        print(f"DATABASE UNAVAILABLE -> {error_details}")
        # Log to CSV audit trail even when DB is down (fixes INC-10!)
        log_run(
            conn=None,
            engine=db_engine,
            reports_dir=reports_dir,
            run_id=run_id,
            batch_name=batch_label,
            source_file=Path(active_sales_file).name,
            start_dt=start_dt,
            end_dt=end_dt,
            run_status=run_status,
            source_count=source_count,
            valid_count=valid_count,
            rejected_count=rejected_count,
            loaded_count=0,
            skipped_count=0,
            error_details=error_details,
        )

    except Exception as exc:
        run_status = "failed"
        # Capture partial rows already written to staging/target before crash
        error_details = f"{type(exc).__name__}: {exc}"
        end_dt = datetime.now()
        print(f"PIPELINE ERROR -> {error_details}")
        if "--verbose" in sys.argv:
            traceback.print_exc()
        log_run(
            conn=conn,
            engine=db_engine,
            reports_dir=reports_dir,
            run_id=run_id,
            batch_name=batch_label,
            source_file=Path(active_sales_file).name,
            start_dt=start_dt,
            end_dt=end_dt,
            run_status=run_status,
            source_count=source_count,
            valid_count=valid_count,
            rejected_count=rejected_count,
            loaded_count=loaded_count,
            skipped_count=skipped_count,
            error_details=error_details,
        )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    return {
        "run_id": run_id,
        "batch_name": batch_label,
        "status": run_status,
        "source_count": source_count,
        "valid_count": valid_count,
        "rejected_count": rejected_count,
        "loaded_count": loaded_count,
        "skipped_count": skipped_count,
        "error_details": error_details,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="NovaMart Automated ETL Pipeline")
    parser.add_argument("--config", default=None, help="Path to pipeline JSON config")
    parser.add_argument("--sales-file", default=None, help="Override input sales CSV file")
    parser.add_argument("--batch-name", default=None, help="Batch label (e.g. BATCH_01, BATCH_02)")
    parser.add_argument("--db-mode", choices=["mysql", "sqlite"], default=None, help="Database engine override")
    parser.add_argument("--host", default=None, help="Override DB host (useful for INC-05 test)")
    parser.add_argument("--port", type=int, default=None, help="Override DB port (useful for INC-05 test)")
    parser.add_argument("--full-reload", action="store_true", help="Disable incremental filtering")
    parser.add_argument("--simulate-partial-fail", action="store_true", help="Simulate INC-06 partial load failure")
    parser.add_argument("--fail-after", type=int, default=10, help="Rows to stage before simulated INC-06 crash")
    parser.add_argument("--recover-staging", action="store_true", help="Recover uncommitted rows in stg_sales")
    parser.add_argument("--no-reconcile", action="store_true", help="Skip reconciliation stage")
    parser.add_argument("--verbose", action="store_true", help="Show full tracebacks on failure")
    args = parser.parse_args()

    if args.recover_staging:
        cfg = load_config(args.config)
        if args.db_mode:
            cfg["database"]["engine"] = args.db_mode
        conn, eng = get_connection(cfg)
        init_schema(conn, eng)
        recovered = recover_staging_records(conn, eng)
        reconcile_and_report(conn, eng, resolve_path(cfg, cfg["paths"]["reports_dir"]))
        conn.close()
        print(f"Recovered {recovered} row(s) from stg_sales safely without duplicates.")
        return

    run_pipeline(
        config_path=args.config,
        sales_file=args.sales_file,
        batch_name=args.batch_name,
        db_mode=args.db_mode,
        incremental=False if args.full_reload else True,
        simulate_partial_fail=args.simulate_partial_fail,
        fail_after_rows=args.fail_after,
        run_reconcile=not args.no_reconcile,
        host_override=args.host,
        port_override=args.port,
    )


if __name__ == "__main__":
    main()
