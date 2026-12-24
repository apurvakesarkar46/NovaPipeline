"""Data validation and quarantine module.

Member 2: Anmol (Work Order B - Validate and Quarantine; INC-02, INC-04, INC-08)
Enforces every NovaMart business rule from Section 4 of the hackathon brief:
  1. order_id must be present and unique in the final sales dataset.
  2. customer_id, product_id, and store_id must match their master datasets.
  3. quantity must be a positive whole number; unit_price must be > 0.
  4. discount must be non-negative and must not exceed gross line amount.
  5. order_date must be valid; invalid dates are rejected and logged.
  6. Unknown or inactive products must be flagged for review, not silently accepted.
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd

MANDATORY_FIELDS = [
    "order_id",
    "order_date",
    "customer_id",
    "product_id",
    "quantity",
    "unit_price",
    "discount",
    "store_id",
]


def _parse_date_strict(raw_val: str) -> str | None:
    """Parse supported date formats strictly; reject invalid calendar dates (INC-08)."""
    s = raw_val.strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _parse_positive_int(raw_val: str) -> int | None:
    """Accept only strictly positive whole numbers (rejects 'three', 1.5, 0, -2)."""
    s = raw_val.strip()
    if not s:
        return None
    try:
        dec = Decimal(s)
    except InvalidOperation:
        return None
    if dec <= 0 or dec != dec.to_integral_value():
        return None
    return int(dec)


def _parse_decimal(raw_val: str) -> Decimal | None:
    """Parse a finite decimal number safely."""
    s = raw_val.strip()
    if not s:
        return None
    try:
        val = Decimal(s)
        if not val.is_finite():
            return None
        return val
    except InvalidOperation:
        return None


def validate_data(
    sales_raw: pd.DataFrame,
    customers_clean: pd.DataFrame,
    products_clean: pd.DataFrame,
    stores_clean: pd.DataFrame,
    allow_inactive_products: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Validate sales rows against all business rules and separate valid vs rejected."""
    valid_customers = set(customers_clean["customer_id"].astype(str).str.strip())
    valid_stores = set(stores_clean["store_id"].astype(str).str.strip())
    product_status = dict(
        zip(
            products_clean["product_id"].astype(str).str.strip(),
            products_clean["active_flag"].astype(int),
        )
    )

    seen_order_ids: set[str] = set()
    valid_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    duplicate_count = 0
    missing_mandatory_count = 0

    for idx, row in sales_raw.iterrows():
        source_row_num = int(idx) + 2  # CSV header is line 1
        reasons: list[str] = []

        raw_dict = {k: str(v) for k, v in row.to_dict().items()}
        order_id = raw_dict.get("order_id", "").strip()
        order_date_raw = raw_dict.get("order_date", "").strip()
        customer_id = raw_dict.get("customer_id", "").strip()
        product_id = raw_dict.get("product_id", "").strip()
        quantity_raw = raw_dict.get("quantity", "").strip()
        unit_price_raw = raw_dict.get("unit_price", "").strip()
        discount_raw = raw_dict.get("discount", "").strip()
        store_id = raw_dict.get("store_id", "").strip()

        # Count missing mandatory values for scorecard
        row_missing = sum(1 for f in MANDATORY_FIELDS if raw_dict.get(f, "").strip() == "")
        missing_mandatory_count += row_missing

        # Rule 1: order_id present & unique within batch
        if not order_id:
            reasons.append("MISSING_ORDER_ID")
        elif order_id in seen_order_ids:
            reasons.append("DUPLICATE_ORDER_ID")
            duplicate_count += 1
        else:
            seen_order_ids.add(order_id)

        # Rule 2: order_date valid (INC-08)
        parsed_date = _parse_date_strict(order_date_raw)
        if parsed_date is None:
            reasons.append("INVALID_ORDER_DATE")

        # Rule 3: referential integrity (INC-04)
        if not customer_id or customer_id not in valid_customers:
            reasons.append("UNKNOWN_CUSTOMER_ID")

        if not product_id or product_id not in product_status:
            reasons.append("UNKNOWN_PRODUCT_ID")
        elif product_status[product_id] == 0 and not allow_inactive_products:
            reasons.append("INACTIVE_PRODUCT_FLAGGED_FOR_REVIEW")

        if not store_id or store_id not in valid_stores:
            reasons.append("UNKNOWN_STORE_ID")

        # Rule 4: quantity must be positive whole number (INC-02)
        qty = _parse_positive_int(quantity_raw)
        if qty is None:
            reasons.append("INVALID_QUANTITY")

        # Rule 5: unit_price must be > 0
        unit_price = _parse_decimal(unit_price_raw)
        if unit_price is None or unit_price <= 0:
            reasons.append("INVALID_UNIT_PRICE")

        # Rule 6: discount >= 0 and <= gross line amount
        discount = _parse_decimal(discount_raw)
        if discount is None or discount < 0:
            reasons.append("INVALID_DISCOUNT")
        elif qty is not None and unit_price is not None and unit_price > 0:
            gross = Decimal(qty) * unit_price
            if discount > gross:
                reasons.append("DISCOUNT_EXCEEDS_GROSS")

        if reasons:
            rejected_rows.append({
                "source_row_number": source_row_num,
                "order_id": order_id or None,
                "raw_payload": json.dumps(raw_dict, ensure_ascii=False),
                "rejection_reason": "; ".join(reasons),
            })
        else:
            valid_rows.append({
                "order_id": order_id,
                "order_date": parsed_date,
                "customer_id": customer_id,
                "product_id": product_id,
                "quantity": qty,
                "unit_price": float(unit_price),
                "discount": float(discount),
                "store_id": store_id,
            })

    valid_df = pd.DataFrame(valid_rows)
    if valid_df.empty:
        valid_df = pd.DataFrame(columns=MANDATORY_FIELDS)

    rejected_df = pd.DataFrame(rejected_rows)
    if rejected_df.empty:
        rejected_df = pd.DataFrame(
            columns=["source_row_number", "order_id", "raw_payload", "rejection_reason"]
        )

    total_rows = len(sales_raw)
    valid_pct = round((len(valid_df) / total_rows * 100.0), 2) if total_rows > 0 else 0.0

    metrics = {
        "total_rows": total_rows,
        "valid_rows": len(valid_df),
        "rejected_rows": len(rejected_df),
        "duplicate_rows": duplicate_count,
        "missing_mandatory_values": missing_mandatory_count,
        "valid_pct": valid_pct,
    }
    return valid_df, rejected_df, metrics
