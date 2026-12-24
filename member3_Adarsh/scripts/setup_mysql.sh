#!/usr/bin/env bash
# ============================================================================
# Setup NovaMart_ETL_DB in MySQL (Linux / macOS)
# Member 3: Adarsh
# Usage:
#   export MYSQL_PASSWORD="your_mysql_password"
#   bash scripts/setup_mysql.sh
# ============================================================================
set -euo pipefail

MYSQL_HOST="${MYSQL_HOST:-localhost}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_USER="${MYSQL_USER:-root}"

if [ -z "${MYSQL_PASSWORD:-}" ]; then
    read -s -p "Enter MySQL password for ${MYSQL_USER}@${MYSQL_HOST}: " MYSQL_PASSWORD
    echo
fi

echo "Creating NovaMart_ETL_DB and tables..."
mysql -h "${MYSQL_HOST}" -P "${MYSQL_PORT}" -u "${MYSQL_USER}" -p"${MYSQL_PASSWORD}" < sql/01_create_database_and_tables.sql
echo "Done! Database NovaMart_ETL_DB is ready."
