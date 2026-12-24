"""Database connection and schema initializer for NovaMart ETL Warehouse.

Member 3: Adarsh (Work Order D - Create the Warehouse; INC-05 handling)
Primary engine: MySQL (NovaMart_ETL_DB) via mysql-connector-python.
Optional engine: sqlite (only when --db-mode sqlite is passed for offline dry-runs).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .config_loader import resolve_path


class DatabaseConnectionError(RuntimeError):
    """Raised when the MySQL warehouse is unreachable or credentials fail (INC-05)."""


def get_connection(cfg: dict[str, Any]) -> tuple[Any, str]:
    """Open connection to configured database engine and return (conn, engine)."""
    db_cfg = cfg["database"]
    engine = str(db_cfg.get("engine", "mysql")).lower().strip()

    if engine == "sqlite":
        db_path = resolve_path(cfg, cfg["paths"].get("sqlite_fallback_path", "data/novamart_etl_local.db"))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn, "sqlite"

    if engine == "mysql":
        try:
            import mysql.connector
            from mysql.connector import Error as MySQLError
        except ImportError as exc:
            raise DatabaseConnectionError(
                "mysql-connector-python is not installed. Run: pip install -r requirements.txt"
            ) from exc

        password = db_cfg.get("password", "")
        if password in ("YOUR_MYSQL_PASSWORD_HERE", "${MYSQL_PASSWORD}"):
            password = ""

        host = db_cfg.get("host", "localhost")
        port = int(db_cfg.get("port", 3306))
        user = db_cfg.get("user", "root")
        database = db_cfg.get("database", "NovaMart_ETL_DB")
        timeout = int(db_cfg.get("connect_timeout", 5))

        try:
            # First ensure database exists
            boot_conn = mysql.connector.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                connection_timeout=timeout,
            )
            cur = boot_conn.cursor()
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cur.close()
            boot_conn.close()

            conn = mysql.connector.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                database=database,
                connection_timeout=timeout,
                autocommit=False,
            )
            return conn, "mysql"
        except MySQLError as exc:
            raise DatabaseConnectionError(
                f"Cannot connect to MySQL at {host}:{port}/{database} as '{user}': {exc}"
            ) from exc

    raise ValueError(f"Unsupported database engine: {engine}. Use 'mysql' or 'sqlite'.")


def init_schema(conn: Any, engine: str) -> None:
    """Create all warehouse tables with keys and constraints if they do not exist."""
    if engine == "mysql":
        sql_file = Path(__file__).resolve().parent.parent / "sql" / "01_create_database_and_tables.sql"
        ddl = sql_file.read_text(encoding="utf-8")
        cur = conn.cursor()
        for statement in ddl.split(";"):
            stmt = statement.strip()
            if not stmt or stmt.upper().startswith("CREATE DATABASE") or stmt.upper().startswith("USE "):
                continue
            cur.execute(stmt)
        conn.commit()
        cur.close()
        return

    # SQLite schema mirror for offline dry-runs and automated CI tests
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            customer_id       TEXT PRIMARY KEY,
            customer_name     TEXT NOT NULL,
            email             TEXT NOT NULL UNIQUE,
            city              TEXT NOT NULL,
            registration_date TEXT NOT NULL,
            updated_at        TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS products (
            product_id      TEXT PRIMARY KEY,
            product_name    TEXT NOT NULL,
            category        TEXT NOT NULL,
            standard_price  REAL NOT NULL CHECK (standard_price > 0),
            active_flag     INTEGER NOT NULL CHECK (active_flag IN (0, 1)),
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stores (
            store_id    TEXT PRIMARY KEY,
            store_name  TEXT NOT NULL,
            city        TEXT NOT NULL,
            region      TEXT NOT NULL,
            updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS etl_run_log (
            run_id             TEXT PRIMARY KEY,
            batch_name         TEXT NOT NULL,
            source_file        TEXT NOT NULL,
            start_time         TEXT NOT NULL,
            end_time           TEXT,
            duration_seconds   REAL,
            run_status         TEXT NOT NULL CHECK (run_status IN ('running', 'success', 'partial_success', 'failed')),
            source_row_count   INTEGER NOT NULL DEFAULT 0,
            valid_row_count    INTEGER NOT NULL DEFAULT 0,
            rejected_row_count INTEGER NOT NULL DEFAULT 0,
            loaded_row_count   INTEGER NOT NULL DEFAULT 0,
            skipped_row_count  INTEGER NOT NULL DEFAULT 0,
            error_details      TEXT
        );

        CREATE TABLE IF NOT EXISTS stg_sales (
            order_id       TEXT NOT NULL,
            order_date     TEXT NOT NULL,
            customer_id    TEXT NOT NULL,
            product_id     TEXT NOT NULL,
            store_id       TEXT NOT NULL,
            quantity       INTEGER NOT NULL,
            unit_price     REAL NOT NULL,
            discount       REAL NOT NULL DEFAULT 0.0,
            gross_amount   REAL NOT NULL,
            net_sales      REAL NOT NULL,
            run_id         TEXT NOT NULL,
            loaded_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS sales (
            order_id       TEXT PRIMARY KEY,
            order_date     TEXT NOT NULL,
            customer_id    TEXT NOT NULL,
            product_id     TEXT NOT NULL,
            store_id       TEXT NOT NULL,
            quantity       INTEGER NOT NULL CHECK (quantity > 0),
            unit_price     REAL NOT NULL CHECK (unit_price > 0),
            discount       REAL NOT NULL CHECK (discount >= 0),
            gross_amount   REAL NOT NULL,
            net_sales      REAL NOT NULL CHECK (net_sales >= 0),
            run_id         TEXT NOT NULL,
            loaded_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at     TEXT DEFAULT CURRENT_TIMESTAMP,
            CHECK (discount <= gross_amount),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
            FOREIGN KEY (product_id)  REFERENCES products (product_id),
            FOREIGN KEY (store_id)    REFERENCES stores (store_id),
            FOREIGN KEY (run_id)      REFERENCES etl_run_log (run_id)
        );

        CREATE TABLE IF NOT EXISTS rejected_records (
            reject_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id            TEXT NOT NULL,
            source_row_number INTEGER,
            order_id          TEXT,
            raw_payload       TEXT NOT NULL,
            rejection_reason  TEXT NOT NULL,
            rejected_at       TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES etl_run_log (run_id)
        );

        CREATE TABLE IF NOT EXISTS data_quality_scorecard (
            scorecard_id             INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id                   TEXT NOT NULL,
            batch_name               TEXT NOT NULL,
            total_rows               INTEGER NOT NULL,
            valid_rows               INTEGER NOT NULL,
            rejected_rows            INTEGER NOT NULL,
            duplicate_rows           INTEGER NOT NULL,
            missing_mandatory_values INTEGER NOT NULL,
            valid_pct                REAL NOT NULL,
            created_at               TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES etl_run_log (run_id)
        );
        """
    )
    conn.commit()
    cur.close()
