# prepare_data.py
# Turns the UCI Excel file (two sheets) into one full CSV and
# 25 monthly CSV files, to simulate regular monthly uploads.
#
# Usage: python scripts/prepare_data.py data/online_retail_II.xlsx

import os
import sys
import pandas as pd

excel_path = sys.argv[1]
os.makedirs("data/monthly", exist_ok=True)

print("Reading Excel file (this takes about a minute) ...")
sheets = pd.read_excel(excel_path, sheet_name=None,
                       dtype={"Invoice": str, "StockCode": str})
for name, sheet in sheets.items():
    print(f"  sheet '{name}': {len(sheet):,} rows")

df = pd.concat(sheets.values(), ignore_index=True)
df.to_csv("data/online_retail_II_full.csv", index=False)
print(f"Saved data/online_retail_II_full.csv with {len(df):,} rows")

df["month"] = df["InvoiceDate"].dt.strftime("%Y_%m")
for month, part in df.groupby("month"):
    part = part.drop(columns=["month"])
    part.to_csv(f"data/monthly/sales_{month}.csv", index=False)
    print(f"  sales_{month}.csv  {len(part):,} rows")

print(f"Done: {df['month'].nunique()} monthly files in data/monthly/")
