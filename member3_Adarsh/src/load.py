"""Warehouse loading module with run control, incremental loading, and staging upsert.

Member 3: Adarsh (Work Orders E & J; INC-03 & INC-06 protection)
Uses stg_sales -> sales upsert keyed on order_id so re-runs and recoveries
never create duplicate records.
"""

from __future__ import annotations

from typing import Any

import pandas as pd


class PartialLoadSimulatedError(RuntimeError):
    """Raised intentionally during INC-06 partial-load recovery demonstrations."""


def _placeholder(engine: str) -> str:
    return "%s" if engine == "mysql" else "?"


def load_master_data(conn: Any, engine: str, master_clean: dict[str, pd.DataFrame]) -> None:
    """Idempotently upsert customers, products, and stores master tables."""
    ph = _placeholder(engine)
    cur = conn.cursor()

    # Customers
    if engine == "mysql":
        cust_sql = (
            "INSERT INTO customers (customer_id, customer_name, email, city, registration_date) "
            f"VALUES ({', '.join([ph] * 5)}) "
            "ON DUPLICATE KEY UPDATE customer_name=VALUES(customer_name), "
            "email=VALUES(email), city=VALUES(city), registration_date=VALUES(registration_date)"
        )
    else:
        cust_sql = (
            "INSERT INTO customers (customer_id, customer_name, email, city, registration_date) "
            f"VALUES ({', '.join([ph] * 5)}) "
            "ON CONFLICT(customer_id) DO UPDATE SET customer_name=excluded.customer_name, "
            "email=excluded.email, city=excluded.city, registration_date=excluded.registration_date"
        )
    cust_rows = [
        (r.customer_id, r.customer_name, r.email, r.city, r.registration_date)
        for r in master_clean["customers"].itertuples(index=False)
    ]
    cur.executemany(cust_sql, cust_rows)

    # Products
    if engine == "mysql":
        prod_sql = (
            "INSERT INTO products (product_id, product_name, category, standard_price, active_flag) "
            f"VALUES ({', '.join([ph] * 5)}) "
            "ON DUPLICATE KEY UPDATE product_name=VALUES(product_name), category=VALUES(category), "
            "standard_price=VALUES(standard_price), active_flag=VALUES(active_flag)"
        )
    else:
        prod_sql = (
            "INSERT INTO products (product_id, product_name, category, standard_price, active_flag) "
            f"VALUES ({', '.join([ph] * 5)}) "
            "ON CONFLICT(product_id) DO UPDATE SET product_name=excluded.product_name, "
            "category=excluded.category, standard_price=excluded.standard_price, "
            "active_flag=excluded.active_flag"
        )
    prod_rows = [
        (r.product_id, r.product_name, r.category, float(r.standard_price), int(r.active_flag))
        for r in master_clean["products"].itertuples(index=False)
    ]
    cur.executemany(prod_sql, prod_rows)

    # Stores
    if engine == "mysql":
        store_sql = (
            "INSERT INTO stores (store_id, store_name, city, region) "
            f"VALUES ({', '.join([ph] * 4)}) "
            "ON DUPLICATE KEY UPDATE store_name=VALUES(store_name), city=VALUES(city), region=VALUES(region)"
        )
    else:
        store_sql = (
            "INSERT INTO stores (store_id, store_name, city, region) "
            f"VALUES ({', '.join([ph] * 4)}) "
            "ON CONFLICT(store_id) DO UPDATE SET store_name=excluded.store_name, "
            "city=excluded.city, region=excluded.region"
        )
    store_rows = [
        (r.store_id, r.store_name, r.city, r.region)
        for r in master_clean["stores"].itertuples(index=False)
    ]
    cur.executemany(store_sql, store_rows)

    conn.commit()
    cur.close()


def save_rejected_records(conn: Any, engine: str, run_id: str, rejected_df: pd.DataFrame) -> None:
    """Persist quarantined rows and rejection reasons into rejected_records table."""
    if rejected_df.empty:
        return
    ph = _placeholder(engine)
    sql = (
        "INSERT INTO rejected_records (run_id, source_row_number, order_id, raw_payload, rejection_reason) "
        f"VALUES ({', '.join([ph] * 5)})"
    )
    rows = [
        (
            run_id,
            int(r.source_row_number),
            None if pd.isna(r.order_id) or str(r.order_id).strip() == "" else str(r.order_id),
            str(r.raw_payload),
            str(r.rejection_reason),
        )
        for r in rejected_df.itertuples(index=False)
    ]
    cur = conn.cursor()
    cur.executemany(sql, rows)
    conn.commit()
    cur.close()


def save_scorecard(conn: Any, engine: str, scorecard: dict[str, Any]) -> None:
    """Persist batch data quality scorecard into warehouse audit table."""
    ph = _placeholder(engine)
    sql = (
        "INSERT INTO data_quality_scorecard "
        "(run_id, batch_name, total_rows, valid_rows, rejected_rows, duplicate_rows, missing_mandatory_values, valid_pct) "
        f"VALUES ({', '.join([ph] * 8)})"
    )
    vals = (
        scorecard["run_id"],
        scorecard["batch_name"],
        int(scorecard["total_rows"]),
        int(scorecard["valid_rows"]),
        int(scorecard["rejected_rows"]),
        int(scorecard["duplicate_rows"]),
        int(scorecard["missing_mandatory_values"]),
        float(scorecard["valid_pct"]),
    )
    cur = conn.cursor()
    cur.execute(sql, vals)
    conn.commit()
    cur.close()


def _get_existing_order_ids(conn: Any) -> set[str]:
    cur = conn.cursor()
    cur.execute("SELECT order_id FROM sales")
    ids = {str(r[0]) for r in cur.fetchall()}
    cur.close()
    return ids


def load_sales_data(
    conn: Any,
    engine: str,
    run_id: str,
    sales_df: pd.DataFrame,
    incremental: bool = True,
    simulate_partial_fail: bool = False,
    fail_after_rows: int = 10,
) -> tuple[int, int]:
    """Load sales safely through stg_sales -> sales upsert.

    Returns:
        (loaded_count, skipped_existing_count)
    """
    if sales_df.empty:
        return 0, 0

    existing_ids = _get_existing_order_ids(conn) if incremental else set()
    to_load = sales_df[~sales_df["order_id"].isin(existing_ids)].copy()
    skipped_count = len(sales_df) - len(to_load)

    if to_load.empty:
        print(f"  -> Incremental check: all {skipped_count} valid order_id(s) already exist in warehouse. Nothing to insert.")
        return 0, skipped_count

    ph = _placeholder(engine)
    cur = conn.cursor()

    stg_sql = (
        "INSERT INTO stg_sales "
        "(order_id, order_date, customer_id, product_id, store_id, "
        "quantity, unit_price, discount, gross_amount, net_sales, run_id) "
        f"VALUES ({', '.join([ph] * 11)})"
    )

    # Clear stale rows for this run_id if any
    cur.execute(f"DELETE FROM stg_sales WHERE run_id = {ph}", (run_id,))

    staged_rows = 0
    for r in to_load.itertuples(index=False):
        cur.execute(
            stg_sql,
            (
                str(r.order_id),
                str(r.order_date),
                str(r.customer_id),
                str(r.product_id),
                str(r.store_id),
                int(r.quantity),
                float(r.unit_price),
                float(r.discount),
                float(r.gross_amount),
                float(r.net_sales),
                run_id,
            ),
        )
        staged_rows += 1
        if simulate_partial_fail and staged_rows >= fail_after_rows:
            conn.commit()  # leave staged partial rows intentionally to prove recovery!
            cur.close()
            raise PartialLoadSimulatedError(
                f"INC-06 simulated partial load failure after staging {staged_rows} of {len(to_load)} row(s). "
                "Run with --recover-staging or re-run the batch to recover safely without duplicates."
            )

    conn.commit()

    # Safe idempotent upsert from stg_sales into sales
    if engine == "mysql":
        merge_sql = (
            "INSERT INTO sales "
            "(order_id, order_date, customer_id, product_id, store_id, "
            "quantity, unit_price, discount, gross_amount, net_sales, run_id) "
            "SELECT order_id, order_date, customer_id, product_id, store_id, "
            "quantity, unit_price, discount, gross_amount, net_sales, run_id "
            f"FROM stg_sales WHERE run_id = {ph} "
            "ON DUPLICATE KEY UPDATE "
            "order_date=VALUES(order_date), customer_id=VALUES(customer_id), "
            "product_id=VALUES(product_id), store_id=VALUES(store_id), "
            "quantity=VALUES(quantity), unit_price=VALUES(unit_price), "
            "discount=VALUES(discount), gross_amount=VALUES(gross_amount), "
            "net_sales=VALUES(net_sales), run_id=VALUES(run_id)"
        )
    else:
        merge_sql = (
            "INSERT INTO sales "
            "(order_id, order_date, customer_id, product_id, store_id, "
            "quantity, unit_price, discount, gross_amount, net_sales, run_id) "
            "SELECT order_id, order_date, customer_id, product_id, store_id, "
            "quantity, unit_price, discount, gross_amount, net_sales, run_id "
            "FROM stg_sales WHERE run_id = " + ph + " "
            "ON CONFLICT(order_id) DO UPDATE SET "
            "order_date=excluded.order_date, customer_id=excluded.customer_id, "
            "product_id=excluded.product_id, store_id=excluded.store_id, "
            "quantity=excluded.quantity, unit_price=excluded.unit_price, "
            "discount=excluded.discount, gross_amount=excluded.gross_amount, "
            "net_sales=excluded.net_sales, run_id=excluded.run_id, "
            "updated_at=CURRENT_TIMESTAMP"
        )

    cur.execute(merge_sql, (run_id,))
    cur.execute(f"DELETE FROM stg_sales WHERE run_id = {ph}", (run_id,))
    conn.commit()
    cur.close()

    return staged_rows, skipped_count
