"""Staging recovery utility for partial-load incidents (INC-06).

Member 3: Adarsh (Work Order G - Recover and Re-run)
Promotes any uncommitted rows left in stg_sales into sales using idempotent
UPSERT logic keyed on order_id, then cleans stg_sales cleanly.
"""

from __future__ import annotations

from typing import Any


def recover_staging_records(conn: Any, engine: str) -> int:
    """Safely merge any leftover rows in stg_sales into sales without duplicates."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM stg_sales")
    pending = int(cur.fetchone()[0])

    if pending == 0:
        cur.close()
        return 0

    if engine == "mysql":
        merge_sql = """
            INSERT INTO sales (
                order_id, order_date, customer_id, product_id, store_id,
                quantity, unit_price, discount, gross_amount, net_sales, run_id
            )
            SELECT
                order_id, order_date, customer_id, product_id, store_id,
                quantity, unit_price, discount, gross_amount, net_sales, run_id
            FROM stg_sales
            ON DUPLICATE KEY UPDATE
                order_date=VALUES(order_date),
                customer_id=VALUES(customer_id),
                product_id=VALUES(product_id),
                store_id=VALUES(store_id),
                quantity=VALUES(quantity),
                unit_price=VALUES(unit_price),
                discount=VALUES(discount),
                gross_amount=VALUES(gross_amount),
                net_sales=VALUES(net_sales),
                run_id=VALUES(run_id)
        """
    else:
        merge_sql = """
            INSERT INTO sales (
                order_id, order_date, customer_id, product_id, store_id,
                quantity, unit_price, discount, gross_amount, net_sales, run_id
            )
            SELECT
                order_id, order_date, customer_id, product_id, store_id,
                quantity, unit_price, discount, gross_amount, net_sales, run_id
            FROM stg_sales
            WHERE 1 = 1
            ON CONFLICT(order_id) DO UPDATE SET
                order_date=excluded.order_date,
                customer_id=excluded.customer_id,
                product_id=excluded.product_id,
                store_id=excluded.store_id,
                quantity=excluded.quantity,
                unit_price=excluded.unit_price,
                discount=excluded.discount,
                gross_amount=excluded.gross_amount,
                net_sales=excluded.net_sales,
                run_id=excluded.run_id,
                updated_at=CURRENT_TIMESTAMP
        """

    cur.execute(merge_sql)
    cur.execute("DELETE FROM stg_sales")
    conn.commit()
    cur.close()
    return pending
