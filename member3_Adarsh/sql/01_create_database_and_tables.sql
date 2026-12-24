-- ============================================================================
-- NovaMart Automated ETL Pipeline - MySQL Data Warehouse DDL
-- Member 3: Adarsh (Work Order D - Create the Warehouse)
-- Database: NovaMart_ETL_DB
-- ============================================================================

CREATE DATABASE IF NOT EXISTS NovaMart_ETL_DB
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE NovaMart_ETL_DB;

-- 1. Customers Master Table
CREATE TABLE IF NOT EXISTS customers (
    customer_id        VARCHAR(20)  NOT NULL,
    customer_name      VARCHAR(120) NOT NULL,
    email              VARCHAR(150) NOT NULL,
    city               VARCHAR(80)  NOT NULL,
    registration_date  DATE         NOT NULL,
    updated_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
                                    ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customers_email (email)
) ENGINE=InnoDB;

-- 2. Products Master Table
CREATE TABLE IF NOT EXISTS products (
    product_id      VARCHAR(20)    NOT NULL,
    product_name    VARCHAR(150)   NOT NULL,
    category        VARCHAR(80)    NOT NULL,
    standard_price  DECIMAL(12, 2) NOT NULL,
    active_flag     TINYINT(1)     NOT NULL DEFAULT 1,
    updated_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
                                   ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id),
    CONSTRAINT chk_products_price_pos CHECK (standard_price > 0),
    CONSTRAINT chk_products_active CHECK (active_flag IN (0, 1))
) ENGINE=InnoDB;

-- 3. Stores Master Table
CREATE TABLE IF NOT EXISTS stores (
    store_id    VARCHAR(20)  NOT NULL,
    store_name  VARCHAR(120) NOT NULL,
    city        VARCHAR(80)  NOT NULL,
    region      VARCHAR(50)  NOT NULL,
    updated_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
                             ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (store_id)
) ENGINE=InnoDB;

-- 4. ETL Run Audit Log Table (Work Order E & L)
CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id            VARCHAR(40)   NOT NULL,
    batch_name        VARCHAR(50)   NOT NULL,
    source_file       VARCHAR(255)  NOT NULL,
    start_time        DATETIME      NOT NULL,
    end_time          DATETIME      NULL,
    duration_seconds  DECIMAL(10,3) NULL,
    run_status        ENUM('running', 'success', 'partial_success', 'failed')
                                    NOT NULL DEFAULT 'running',
    source_row_count  INT           NOT NULL DEFAULT 0,
    valid_row_count   INT           NOT NULL DEFAULT 0,
    rejected_row_count INT          NOT NULL DEFAULT 0,
    loaded_row_count  INT           NOT NULL DEFAULT 0,
    skipped_row_count INT           NOT NULL DEFAULT 0,
    error_details     TEXT          NULL,
    PRIMARY KEY (run_id),
    INDEX idx_run_log_status (run_status),
    INDEX idx_run_log_start (start_time)
) ENGINE=InnoDB;

-- 5. Staging Table for Safe Partial-Load Recovery & Upsert (Work Order G & M)
CREATE TABLE IF NOT EXISTS stg_sales (
    order_id       VARCHAR(20)    NOT NULL,
    order_date     DATE           NOT NULL,
    customer_id    VARCHAR(20)    NOT NULL,
    product_id     VARCHAR(20)    NOT NULL,
    store_id       VARCHAR(20)    NOT NULL,
    quantity       INT            NOT NULL,
    unit_price     DECIMAL(12, 2) NOT NULL,
    discount       DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    gross_amount   DECIMAL(14, 2) NOT NULL,
    net_sales      DECIMAL(14, 2) NOT NULL,
    run_id         VARCHAR(40)    NOT NULL,
    loaded_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_stg_order (order_id),
    INDEX idx_stg_run (run_id)
) ENGINE=InnoDB;

-- 6. Final Sales Fact Table with Strict Keys & Business Constraints
CREATE TABLE IF NOT EXISTS sales (
    order_id       VARCHAR(20)    NOT NULL,
    order_date     DATE           NOT NULL,
    customer_id    VARCHAR(20)    NOT NULL,
    product_id     VARCHAR(20)    NOT NULL,
    store_id       VARCHAR(20)    NOT NULL,
    quantity       INT            NOT NULL,
    unit_price     DECIMAL(12, 2) NOT NULL,
    discount       DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    gross_amount   DECIMAL(14, 2) NOT NULL,
    net_sales      DECIMAL(14, 2) NOT NULL,
    run_id         VARCHAR(40)    NOT NULL,
    loaded_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
                                  ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (order_id),
    INDEX idx_sales_order_date (order_date),
    INDEX idx_sales_run_id (run_id),
    CONSTRAINT fk_sales_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_sales_product  FOREIGN KEY (product_id)  REFERENCES products (product_id),
    CONSTRAINT fk_sales_store    FOREIGN KEY (store_id)    REFERENCES stores (store_id),
    CONSTRAINT fk_sales_run      FOREIGN KEY (run_id)      REFERENCES etl_run_log (run_id),
    CONSTRAINT chk_sales_qty_pos      CHECK (quantity > 0),
    CONSTRAINT chk_sales_price_pos    CHECK (unit_price > 0),
    CONSTRAINT chk_sales_discount_nn  CHECK (discount >= 0),
    CONSTRAINT chk_sales_discount_cap CHECK (discount <= gross_amount),
    CONSTRAINT chk_sales_net_nn       CHECK (net_sales >= 0)
) ENGINE=InnoDB;

-- 7. Rejected Records Quarantine Table (Work Order B)
CREATE TABLE IF NOT EXISTS rejected_records (
    reject_id         BIGINT        NOT NULL AUTO_INCREMENT,
    run_id            VARCHAR(40)   NOT NULL,
    source_row_number INT           NULL,
    order_id          VARCHAR(50)   NULL,
    raw_payload       TEXT          NOT NULL,
    rejection_reason  VARCHAR(500)  NOT NULL,
    rejected_at       TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (reject_id),
    INDEX idx_reject_run (run_id),
    INDEX idx_reject_reason (rejection_reason(191)),
    CONSTRAINT fk_reject_run FOREIGN KEY (run_id) REFERENCES etl_run_log (run_id)
) ENGINE=InnoDB;

-- 8. Data Quality Scorecard Table (Work Order K)
CREATE TABLE IF NOT EXISTS data_quality_scorecard (
    scorecard_id             BIGINT        NOT NULL AUTO_INCREMENT,
    run_id                   VARCHAR(40)   NOT NULL,
    batch_name               VARCHAR(50)   NOT NULL,
    total_rows               INT           NOT NULL,
    valid_rows               INT           NOT NULL,
    rejected_rows            INT           NOT NULL,
    duplicate_rows           INT           NOT NULL,
    missing_mandatory_values INT           NOT NULL,
    valid_pct                DECIMAL(6, 2) NOT NULL,
    created_at               TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (scorecard_id),
    CONSTRAINT fk_scorecard_run FOREIGN KEY (run_id) REFERENCES etl_run_log (run_id)
) ENGINE=InnoDB;
