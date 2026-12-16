# cleaning.py
# Cleaning and validation rules for the retail sales data.
# pandas reads the file, DuckDB SQL applies the rules.

import time
import pandas as pd
import duckdb

REQUIRED_COLUMNS = ["Invoice", "StockCode", "Description", "Quantity",
                    "InvoiceDate", "Price", "Customer ID", "Country"]

# order matters: a row gets the first rule it breaks
RULES = ["missing_required", "bad_type", "cancelled",
         "non_positive_quantity", "non_positive_price", "duplicate"]


def read_sales_file(path_or_buffer):
    """Read a sales CSV. Everything is read as text so that bad values
    can be checked by the rules instead of crashing the read."""
    df = pd.read_csv(path_or_buffer, dtype=str, keep_default_na=False)
    return df


def check_columns(df):
    """Return a list of required columns that are missing from the file."""
    missing = []
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            missing.append(col)
    return missing


RULES_SQL = """
WITH base AS (
    SELECT
        *,
        ROW_NUMBER() OVER () AS row_id,
        NULLIF(TRIM("Invoice"), '')       AS inv,
        NULLIF(TRIM("StockCode"), '')     AS code,
        NULLIF(TRIM("Quantity"), '')      AS qty_txt,
        NULLIF(TRIM("Price"), '')         AS price_txt,
        NULLIF(TRIM("InvoiceDate"), '')   AS date_txt,
        TRY_CAST(NULLIF(TRIM("Quantity"), '') AS DOUBLE)     AS qty_num,
        TRY_CAST(NULLIF(TRIM("Price"), '') AS DOUBLE)        AS price_num,
        TRY_CAST(NULLIF(TRIM("InvoiceDate"), '') AS TIMESTAMP) AS date_ts
    FROM sales
),
dups AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY "Invoice", "StockCode", "Description", "Quantity",
                         "InvoiceDate", "Price", "Customer ID", "Country"
            ORDER BY row_id
        ) AS copy_number
    FROM base
)
SELECT
    *,
    CASE
        WHEN inv IS NULL OR code IS NULL OR qty_txt IS NULL
             OR price_txt IS NULL OR date_txt IS NULL THEN 'missing_required'
        WHEN qty_num IS NULL OR price_num IS NULL OR date_ts IS NULL THEN 'bad_type'
        WHEN UPPER(inv) LIKE 'C%' THEN 'cancelled'
        WHEN qty_num <= 0 THEN 'non_positive_quantity'
        WHEN price_num <= 0 THEN 'non_positive_price'
        WHEN copy_number > 1 THEN 'duplicate'
        ELSE NULL
    END AS reject_reason,
    CASE WHEN NULLIF(TRIM("Customer ID"), '') IS NULL THEN TRUE ELSE FALSE END
        AS missing_customer_id
FROM dups
ORDER BY row_id
"""


def clean_data(df):
    """Apply all rules. Returns (clean_df, rejected_df, summary dict)."""
    start = time.time()

    missing_cols = check_columns(df)
    if missing_cols:
        raise ValueError("File is missing required columns: " + ", ".join(missing_cols))

    df = df[REQUIRED_COLUMNS].copy()

    con = duckdb.connect()
    con.execute("SET enable_progress_bar = false")
    con.register("sales", df)
    result = con.execute(RULES_SQL).df()
    con.close()

    rejected = result[result["reject_reason"].notna()]
    clean = result[result["reject_reason"].isna()]

    # rejected file keeps the original text values plus the reason
    rejected = rejected[REQUIRED_COLUMNS + ["reject_reason"]].reset_index(drop=True)

    # clean file gets proper data types
    clean = pd.DataFrame({
        "Invoice": clean["inv"],
        "StockCode": clean["code"],
        "Description": clean["Description"],
        "Quantity": clean["qty_num"].astype("int64"),
        "InvoiceDate": clean["date_ts"],
        "Price": clean["price_num"],
        "Customer ID": clean["Customer ID"].str.replace(".0", "", regex=False).replace("", None),
        "Country": clean["Country"],
        "missing_customer_id": clean["missing_customer_id"],
    }).reset_index(drop=True)
    clean["Revenue"] = (clean["Quantity"] * clean["Price"]).round(2)

    summary = make_summary(len(df), clean, rejected, time.time() - start)
    return clean, rejected, summary


def make_summary(total_rows, clean, rejected, seconds):
    """Data quality summary as a simple dictionary."""
    counts = rejected["reject_reason"].value_counts().to_dict()
    rows_removed = {}
    for rule in RULES:
        rows_removed[rule] = int(counts.get(rule, 0))

    summary = {
        "rows_in": int(total_rows),
        "rows_clean": int(len(clean)),
        "rows_rejected": int(len(rejected)),
        "rejected_percent": round(len(rejected) / total_rows * 100, 2) if total_rows else 0,
        "rows_removed_per_rule": rows_removed,
        "missing_customer_id_kept": int(clean["missing_customer_id"].sum()),
        "processing_seconds": round(seconds, 2),
    }
    return summary
