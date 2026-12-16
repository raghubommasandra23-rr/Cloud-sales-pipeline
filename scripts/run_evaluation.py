# run_evaluation.py
# Measures the pipeline against the targets in the proposal (Section 12):
#   error detection, false removals, run time, reliability (25 monthly files)
#   and behaviour on a wrong-format file.
#
# Usage:
#   python scripts/run_evaluation.py          (processing only, on this computer)
#   python scripts/run_evaluation.py --s3     (also upload to and save in S3)

import os
import sys
import json
import time
import glob
import pandas as pd
from dotenv import load_dotenv

sys.path.append(".")
from pipeline.cleaning import read_sales_file, clean_data

load_dotenv()
use_s3 = "--s3" in sys.argv
if use_s3:
    from pipeline import storage

os.makedirs("results", exist_ok=True)
results = {}


def run_one(path):
    """Run the whole pipeline on one file and return its summary."""
    start = time.time()
    name = os.path.basename(path)
    if use_s3:
        with open(path, "rb") as f:
            key = storage.upload_raw(f.read(), name)
        df = read_sales_file(storage.download_file(key))
    else:
        df = read_sales_file(path)
    clean, rejected, summary = clean_data(df)
    if use_s3:
        storage.save_results(clean, rejected, summary, name)
    summary["file"] = name
    summary["total_seconds"] = round(time.time() - start, 2)
    return summary


# 1. Error detection on the seeded file (RQ2)
with open("tests/data/expected_counts.json") as f:
    expected = json.load(f)
s = run_one("tests/data/seeded_errors.csv")
caught = 0
for rule, count in expected["seeded_errors"].items():
    caught += min(s["rows_removed_per_rule"][rule], count)
results["error_detection_percent"] = round(caught / expected["total_seeded"] * 100, 2)
results["seeded_errors"] = expected["total_seeded"]
results["seeded_errors_caught"] = caught

# 2. False removals on a file with only good rows (RQ2)
s = run_one("tests/data/clean_only.csv")
results["false_removal_percent"] = round(s["rows_rejected"] / s["rows_in"] * 100, 2)

# 3. Reliability: all 25 monthly files (RQ3)
monthly = []
for path in sorted(glob.glob("data/monthly/*.csv")):
    try:
        monthly.append(run_one(path))
        print(f"OK    {os.path.basename(path)}  {monthly[-1]['total_seconds']} s")
    except Exception as e:
        print(f"FAIL  {os.path.basename(path)}  {e}")
results["monthly_files_total"] = len(glob.glob("data/monthly/*.csv"))
results["monthly_files_ok"] = len(monthly)
if monthly:
    secs = [m["total_seconds"] for m in monthly]
    results["monthly_avg_seconds"] = round(sum(secs) / len(secs), 2)
    results["monthly_max_seconds"] = max(secs)
    rows = []
    for m in monthly:
        row = {"file": m["file"], "rows_in": m["rows_in"], "rows_clean": m["rows_clean"],
               "rows_rejected": m["rows_rejected"], "seconds": m["total_seconds"]}
        row.update(m["rows_removed_per_rule"])
        rows.append(row)
    pd.DataFrame(rows).to_csv("results/monthly_results.csv", index=False)

# 4. Run time on the full dataset (RQ3)
if os.path.exists("data/online_retail_II_full.csv"):
    s = run_one("data/online_retail_II_full.csv")
    results["full_dataset_seconds"] = s["total_seconds"]
    results["full_dataset_summary"] = s

# 5. Wrong-format file: must give a clear error, not a crash
pd.DataFrame({"order": [1, 2], "amount": [10, 20]}).to_csv("results/wrong_format.csv", index=False)
try:
    run_one("results/wrong_format.csv")
    results["wrong_format_file"] = "accepted (unexpected)"
except ValueError as e:
    results["wrong_format_file"] = "clear error: " + str(e)

results["mode"] = "S3" if use_s3 else "local processing only"
with open("results/evaluation_results.json", "w") as f:
    json.dump(results, f, indent=2)
print(json.dumps({k: v for k, v in results.items() if k != "full_dataset_summary"}, indent=2))
