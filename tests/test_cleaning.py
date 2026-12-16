# test_cleaning.py
# One test for each cleaning rule, plus tests on the seeded test file.
# Run with:  pytest -v

import json
import io
import pandas as pd
import pytest

from pipeline.cleaning import read_sales_file, clean_data, check_columns

GOOD_ROW = {
    "Invoice": "489434", "StockCode": "85048",
    "Description": "15CM CHRISTMAS GLASS BALL 20 LIGHTS",
    "Quantity": "12", "InvoiceDate": "2009-12-01 07:45:00",
    "Price": "6.95", "Customer ID": "13085", "Country": "United Kingdom",
}


def make_df(rows):
    return pd.DataFrame(rows).astype(str)


def reason_of(row):
    """Clean a file with one good row and one test row, return the test row's reason."""
    df = make_df([GOOD_ROW, row])
    clean, rejected, summary = clean_data(df)
    if len(rejected) == 0:
        return None
    return rejected["reject_reason"].iloc[0]


def test_good_row_is_kept():
    clean, rejected, summary = clean_data(make_df([GOOD_ROW]))
    assert len(clean) == 1
    assert len(rejected) == 0
    assert clean["Revenue"].iloc[0] == 83.4


def test_missing_column_gives_clear_error():
    df = make_df([GOOD_ROW]).drop(columns=["Price"])
    assert check_columns(df) == ["Price"]
    with pytest.raises(ValueError):
        clean_data(df)


@pytest.mark.parametrize("col", ["Invoice", "StockCode", "Quantity", "Price", "InvoiceDate"])
def test_missing_required_value(col):
    row = dict(GOOD_ROW, **{col: ""})
    assert reason_of(row) == "missing_required"


@pytest.mark.parametrize("col,bad", [("Quantity", "abc"), ("Price", "12,50"),
                                     ("InvoiceDate", "not a date")])
def test_bad_type(col, bad):
    row = dict(GOOD_ROW, **{col: bad})
    assert reason_of(row) == "bad_type"


def test_cancelled_invoice():
    row = dict(GOOD_ROW, Invoice="C489449", Quantity="-12")
    assert reason_of(row) == "cancelled"


@pytest.mark.parametrize("qty", ["0", "-1"])
def test_non_positive_quantity(qty):
    row = dict(GOOD_ROW, Invoice="489500", Quantity=qty)
    assert reason_of(row) == "non_positive_quantity"


@pytest.mark.parametrize("price", ["0", "-11062.06"])
def test_non_positive_price(price):
    row = dict(GOOD_ROW, Invoice="A563186", Price=price)
    assert reason_of(row) == "non_positive_price"


def test_exact_duplicate_removed_once():
    df = make_df([GOOD_ROW, GOOD_ROW, GOOD_ROW])
    clean, rejected, summary = clean_data(df)
    assert len(clean) == 1
    assert summary["rows_removed_per_rule"]["duplicate"] == 2


def test_missing_customer_id_is_kept_and_flagged():
    row = dict(GOOD_ROW, **{"Customer ID": ""})
    clean, rejected, summary = clean_data(make_df([row]))
    assert len(clean) == 1
    assert bool(clean["missing_customer_id"].iloc[0]) is True


def test_no_rows_lost():
    df = read_sales_file("tests/data/seeded_errors.csv")
    clean, rejected, summary = clean_data(df)
    assert len(clean) + len(rejected) == len(df)


def test_seeded_file_all_errors_caught():
    with open("tests/data/expected_counts.json") as f:
        expected = json.load(f)
    df = read_sales_file("tests/data/seeded_errors.csv")
    clean, rejected, summary = clean_data(df)
    for rule, count in expected["seeded_errors"].items():
        assert summary["rows_removed_per_rule"][rule] == count, rule
    assert summary["missing_customer_id_kept"] == expected["missing_customer_id_kept"]


def test_clean_file_has_no_false_removals():
    df = read_sales_file("tests/data/clean_only.csv")
    clean, rejected, summary = clean_data(df)
    assert len(rejected) == 0


def test_reads_uploaded_file_buffer():
    text = make_df([GOOD_ROW]).to_csv(index=False)
    df = read_sales_file(io.StringIO(text))
    clean, rejected, summary = clean_data(df)
    assert len(clean) == 1
