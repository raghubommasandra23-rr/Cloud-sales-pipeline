# make_seeded_file.py
# Builds a small test file from real clean rows and then adds a known
# number of errors for each rule. The tests check that every seeded
# error is caught and that no good row is removed.
#
# Usage: python scripts/make_seeded_file.py data/online_retail_II_full.csv

import sys
import json
import random
import pandas as pd

sys.path.append(".")
from pipeline.cleaning import read_sales_file, clean_data, REQUIRED_COLUMNS

random.seed(42)

source = sys.argv[1]
df = read_sales_file(source)

# take 500 rows that are already clean and have a customer id
clean, rejected, summary = clean_data(df.sample(20000, random_state=42))
good = clean[clean["missing_customer_id"] == False].sample(500, random_state=1)
good = good[REQUIRED_COLUMNS].copy()
good["InvoiceDate"] = good["InvoiceDate"].astype(str)
good = good.astype(str)
good = good.drop_duplicates()
good = good.reset_index(drop=True)

rows = []
seeded = {"missing_required": 0, "bad_type": 0, "cancelled": 0,
          "non_positive_quantity": 0, "non_positive_price": 0, "duplicate": 0}


def pick():
    return good.iloc[random.randint(0, len(good) - 1)].copy()


# missing required values
for col in ["Invoice", "StockCode", "Quantity", "Price", "InvoiceDate"]:
    for i in range(4):
        r = pick()
        r[col] = ""
        rows.append(r)
        seeded["missing_required"] += 1

# wrong data types
for col, bad in [("Quantity", "abc"), ("Price", "12,50"), ("InvoiceDate", "not a date")]:
    for i in range(5):
        r = pick()
        r[col] = bad
        rows.append(r)
        seeded["bad_type"] += 1

# cancelled invoices
for i in range(15):
    r = pick()
    r["Invoice"] = "C" + r["Invoice"]
    r["Quantity"] = str(-abs(int(r["Quantity"])))
    rows.append(r)
    seeded["cancelled"] += 1

# zero or negative quantity
for i in range(15):
    r = pick()
    r["Quantity"] = str(random.choice([0, -1, -5, -12]))
    rows.append(r)
    seeded["non_positive_quantity"] += 1

# zero or negative price
for i in range(15):
    r = pick()
    r["Price"] = str(random.choice([0, 0.0, -1.5, -11062.06]))
    rows.append(r)
    seeded["non_positive_price"] += 1

# exact duplicates of good rows
for i in range(20):
    rows.append(good.iloc[i].copy())
    seeded["duplicate"] += 1

# missing customer id: these are valid sales and must be KEPT
kept_missing_customer = 0
for i in range(20, 40):
    good.loc[i, "Customer ID"] = ""
    kept_missing_customer += 1

errors = pd.DataFrame(rows)
test_file = pd.concat([good, errors], ignore_index=True)
test_file = test_file.sample(frac=1, random_state=7).reset_index(drop=True)
test_file.to_csv("tests/data/seeded_errors.csv", index=False)

# a file with only good rows, to measure false removals
good.to_csv("tests/data/clean_only.csv", index=False)

expected = {
    "good_rows": len(good),
    "seeded_errors": seeded,
    "total_seeded": sum(seeded.values()),
    "missing_customer_id_kept": kept_missing_customer,
}
with open("tests/data/expected_counts.json", "w") as f:
    json.dump(expected, f, indent=2)

print(json.dumps(expected, indent=2))
