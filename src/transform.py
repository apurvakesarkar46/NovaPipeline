"""Data cleaning, standardisation, and transformation module.

Member 2: Anmol (Work Order C - Transform and Standardise)
Standardises column names, trims whitespace, normalises city/category text,
converts dates and numeric types, joins master dimensions, and computes
gross_amount and net_sales.
"""

from __future__ import annotations

import pandas as pd


def _normalize_title(series: pd.Series) -> pd.Series:
    """Trim extra whitespace and convert to consistent Title Case."""
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.title()
    )


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    return out


def transform_master_data(raw_datasets: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Clean and standardise customers, products, and stores master tables."""
    # Customers
    cust = _standardize_columns(raw_datasets["customers"])
    cust["customer_id"] = cust["customer_id"].astype(str).str.strip()
    cust["customer_name"] = _normalize_title(cust["customer_name"])
    cust["email"] = cust["email"].astype(str).str.strip().str.lower()
    cust["city"] = _normalize_title(cust["city"])
    cust["registration_date"] = pd.to_datetime(cust["registration_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    cust = cust.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)

    # Products
    prod = _standardize_columns(raw_datasets["products"])
    prod["product_id"] = prod["product_id"].astype(str).str.strip()
    prod["product_name"] = prod["product_name"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    prod["category"] = _normalize_title(prod["category"])
    prod["standard_price"] = pd.to_numeric(prod["standard_price"], errors="coerce").round(2)
    prod["active_flag"] = pd.to_numeric(prod["active_flag"], errors="coerce").fillna(0).astype(int)
    prod = prod.drop_duplicates(subset=["product_id"], keep="first").reset_index(drop=True)

    # Stores
    stores = _standardize_columns(raw_datasets["stores"])
    stores["store_id"] = stores["store_id"].astype(str).str.strip()
    stores["store_name"] = stores["store_name"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    stores["city"] = _normalize_title(stores["city"])
    stores["region"] = _normalize_title(stores["region"])
    stores = stores.drop_duplicates(subset=["store_id"], keep="first").reset_index(drop=True)

    return {
        "customers": cust,
        "products": prod,
        "stores": stores,
    }


def transform_sales_data(
    valid_sales: pd.DataFrame,
    customers_clean: pd.DataFrame,
    products_clean: pd.DataFrame,
    stores_clean: pd.DataFrame,
) -> pd.DataFrame:
    """Convert numeric/date fields, calculate gross_amount & net_sales, join masters."""
    expected_cols = [
        "order_id", "order_date", "customer_id", "product_id", "store_id",
        "quantity", "unit_price", "discount", "gross_amount", "net_sales",
        "customer_name", "customer_city", "product_name", "category",
        "store_name", "store_city", "region",
    ]
    if valid_sales.empty:
        return pd.DataFrame(columns=expected_cols)

    df = _standardize_columns(valid_sales)
    df["order_id"] = df["order_id"].astype(str).str.strip()
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df["product_id"] = df["product_id"].astype(str).str.strip()
    df["store_id"] = df["store_id"].astype(str).str.strip()
    df["order_date"] = pd.to_datetime(df["order_date"]).dt.strftime("%Y-%m-%d")

    df["quantity"] = pd.to_numeric(df["quantity"]).astype(int)
    df["unit_price"] = pd.to_numeric(df["unit_price"]).round(2)
    df["discount"] = pd.to_numeric(df["discount"]).round(2)

    # Core financial metrics (Section 4)
    df["gross_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    df["net_sales"] = (df["gross_amount"] - df["discount"]).round(2)

    # Enrich with master dimensions for reporting dataset
    df = df.merge(
        customers_clean[["customer_id", "customer_name", "city"]].rename(
            columns={"city": "customer_city"}
        ),
        on="customer_id",
        how="left",
    )
    df = df.merge(
        products_clean[["product_id", "product_name", "category"]],
        on="product_id",
        how="left",
    )
    df = df.merge(
        stores_clean[["store_id", "store_name", "city", "region"]].rename(
            columns={"city": "store_city"}
        ),
        on="store_id",
        how="left",
    )

    return df[expected_cols].reset_index(drop=True)
