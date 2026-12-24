"""Reconciliation, post-load verification, and SQL business reporting module.

Member 4: Juved MahammadRafik Attar (Zaid) (Work Orders F, L, M; Section 7 - All 10 SQL checks)
Executes all warehouse integrity assertions and analytical queries, saving
clean CSV and formatted text reports under reports/.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


def _run_query(conn: Any, sql: str) -> pd.DataFrame:
    """Execute SQL query and return DataFrame (works for mysql-connector and sqlite3)."""
    cur = conn.cursor()
    cur.execute(sql)
    cols = [desc[0] for desc in cur.description] if cur.description else []
    rows = cur.fetchall()
    cur.close()
    return pd.DataFrame(rows, columns=cols)


def reconcile_and_report(conn: Any, engine: str, reports_dir: Path) -> dict[str, Any]:
    """Run reconciliation, post-load checks, and all 10 required SQL queries."""
    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. Reconciliation report per run_id (Q10 + counts check)
    recon_sql = """
        SELECT
            run_id,
            batch_name,
            run_status,
            source_row_count,
            valid_row_count,
            rejected_row_count,
            loaded_row_count,
            skipped_row_count,
            (valid_row_count + rejected_row_count) AS checked_total,
            (source_row_count - (valid_row_count + rejected_row_count)) AS source_diff,
            (valid_row_count - (loaded_row_count + skipped_row_count)) AS load_diff,
            error_details
        FROM etl_run_log
        ORDER BY start_time
    """
    recon_df = _run_query(conn, recon_sql)
    recon_df.to_csv(reports_dir / "reconciliation_report.csv", index=False)

    # 2. Post-load verification checks (Work Order M)
    checks = [
        (
            "Valid Customer/Product/Store References",
            """
            SELECT COUNT(*) AS issue_count
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN products p ON s.product_id = p.product_id
            LEFT JOIN stores st ON s.store_id = st.store_id
            WHERE c.customer_id IS NULL OR p.product_id IS NULL OR st.store_id IS NULL
            """,
        ),
        (
            "Non-Negative Order Totals & Accurate net_sales Formula",
            """
            SELECT COUNT(*) AS issue_count
            FROM sales
            WHERE net_sales < 0
               OR discount < 0
               OR discount > gross_amount
               OR ABS(net_sales - ((quantity * unit_price) - discount)) > 0.01
            """,
        ),
        (
            "Positive Quantities & Unit Prices",
            "SELECT COUNT(*) AS issue_count FROM sales WHERE quantity <= 0 OR unit_price <= 0",
        ),
        (
            "No Duplicate order_id Values in Target sales",
            "SELECT COUNT(*) AS issue_count FROM (SELECT order_id FROM sales GROUP BY order_id HAVING COUNT(*) > 1) t",
        ),
        (
            "No Inactive Products Loaded Silently",
            "SELECT COUNT(*) AS issue_count FROM sales s JOIN products p ON s.product_id = p.product_id WHERE p.active_flag = 0",
        ),
        (
            "No Uncommitted Leftover Rows in stg_sales",
            "SELECT COUNT(*) AS issue_count FROM stg_sales",
        ),
    ]

    check_rows = []
    for label, sql in checks:
        df = _run_query(conn, sql)
        issue_count = int(df.iloc[0]["issue_count"])
        check_rows.append({
            "check_name": label,
            "issue_count": issue_count,
            "status": "PASS" if issue_count == 0 else "FAIL",
        })

    validation_df = pd.DataFrame(check_rows)
    validation_df.to_csv(reports_dir / "post_load_validation_report.csv", index=False)

    # 3. All 10 Section 7 SQL Checks
    sql_queries = [
        (
            "Q1_total_orders_and_net_sales_latest_run",
            """
            SELECT run_id, COUNT(*) AS total_orders,
                   ROUND(SUM(gross_amount), 2) AS total_gross_amount,
                   ROUND(SUM(discount), 2) AS total_discount,
                   ROUND(SUM(net_sales), 2) AS total_net_sales
            FROM sales
            WHERE run_id = (
                SELECT run_id FROM etl_run_log
                WHERE run_status IN ('success', 'partial_success')
                ORDER BY start_time DESC LIMIT 1
            )
            GROUP BY run_id
            """,
        ),
        (
            "Q2_daily_net_sales",
            """
            SELECT order_date, COUNT(*) AS order_count, SUM(quantity) AS units_sold,
                   ROUND(SUM(net_sales), 2) AS daily_net_sales
            FROM sales
            GROUP BY order_date
            ORDER BY order_date
            """,
        ),
        (
            "Q3_sales_by_store_and_region",
            """
            SELECT st.region, st.store_id, st.store_name, st.city,
                   COUNT(s.order_id) AS order_count,
                   ROUND(SUM(s.net_sales), 2) AS total_net_sales
            FROM sales s
            JOIN stores st ON s.store_id = st.store_id
            GROUP BY st.region, st.store_id, st.store_name, st.city
            ORDER BY total_net_sales DESC
            """,
        ),
        (
            "Q4_sales_by_product_category",
            """
            SELECT p.category, COUNT(s.order_id) AS order_count,
                   SUM(s.quantity) AS total_units,
                   ROUND(SUM(s.net_sales), 2) AS category_net_sales
            FROM sales s
            JOIN products p ON s.product_id = p.product_id
            GROUP BY p.category
            ORDER BY category_net_sales DESC
            """,
        ),
        (
            "Q5_top_5_products_by_net_sales",
            """
            SELECT p.product_id, p.product_name, p.category,
                   SUM(s.quantity) AS total_units,
                   ROUND(SUM(s.net_sales), 2) AS product_net_sales
            FROM sales s
            JOIN products p ON s.product_id = p.product_id
            GROUP BY p.product_id, p.product_name, p.category
            ORDER BY product_net_sales DESC
            LIMIT 5
            """,
        ),
        (
            "Q6_orders_missing_master_references",
            """
            SELECT s.order_id, s.customer_id, s.product_id, s.store_id
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN products p ON s.product_id = p.product_id
            LEFT JOIN stores st ON s.store_id = st.store_id
            WHERE c.customer_id IS NULL OR p.product_id IS NULL OR st.store_id IS NULL
            """,
        ),
        (
            "Q7_duplicate_order_ids",
            """
            SELECT 'sales' AS table_name, order_id, COUNT(*) AS dup_count
            FROM sales GROUP BY order_id HAVING COUNT(*) > 1
            UNION ALL
            SELECT 'stg_sales' AS table_name, order_id, COUNT(*) AS dup_count
            FROM stg_sales GROUP BY order_id HAVING COUNT(*) > 1
            """,
        ),
        (
            "Q8_rejected_count_by_reason",
            """
            SELECT rejection_reason, COUNT(*) AS rejected_count
            FROM rejected_records
            GROUP BY rejection_reason
            ORDER BY rejected_count DESC
            """,
        ),
        (
            "Q9_pipeline_runs_by_status",
            """
            SELECT run_status, COUNT(*) AS run_count,
                   ROUND(AVG(duration_seconds), 3) AS avg_duration_sec
            FROM etl_run_log
            GROUP BY run_status
            ORDER BY run_count DESC
            """,
        ),
        (
            "Q10_source_valid_rejected_loaded_comparison",
            recon_sql,
        ),
    ]

    txt_sections = [
        "=" * 80,
        "NOVAMART ETL PIPELINE - SQL BUSINESS & VALIDATION QUERY RESULTS",
        "=" * 80,
    ]
    combined_rows = []
    for name, qsql in sql_queries:
        df = _run_query(conn, qsql)
        txt_sections.append(f"\n--- {name} ({len(df)} row(s)) ---")
        if df.empty:
            txt_sections.append("(0 rows returned)")
        else:
            txt_sections.append(df.to_string(index=False))
            for rec in df.to_dict(orient="records"):
                combined_rows.append({"query_name": name, "row_json": str(rec)})

    (reports_dir / "sql_query_results.txt").write_text("\n".join(txt_sections) + "\n", encoding="utf-8")
    pd.DataFrame(combined_rows).to_csv(reports_dir / "sql_query_results.csv", index=False)

    # Grand totals snapshot
    kpi_df = _run_query(
        conn,
        """
        SELECT
            (SELECT COUNT(*) FROM customers) AS customers,
            (SELECT COUNT(*) FROM products)  AS products,
            (SELECT COUNT(*) FROM stores)    AS stores,
            (SELECT COUNT(*) FROM sales)     AS sales_orders,
            (SELECT ROUND(COALESCE(SUM(net_sales), 0), 2) FROM sales) AS total_net_sales,
            (SELECT COUNT(*) FROM rejected_records) AS rejected_records,
            (SELECT COUNT(*) FROM etl_run_log) AS total_runs
        """,
    )
    kpis = kpi_df.iloc[0].to_dict()
    return {
        "reconciliation_df": recon_df,
        "validation_df": validation_df,
        "kpis": kpis,
    }
