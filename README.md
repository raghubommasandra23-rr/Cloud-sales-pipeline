# Automated Cloud Data Pipeline Using Terraform, AWS and CI/CD

MSc Data Science Capstone, Winter 2026/27. Raghu Srinivasareddy.

A user uploads a retail sales CSV in a Streamlit app. The file is saved in Amazon S3 (`raw/`),
cleaned and validated with pandas and DuckDB SQL, and the clean file, the rejected rows and a
data quality summary are saved back to S3 (`processed/`). The S3 bucket is created with
Terraform, the app runs in Docker, and GitHub Actions runs the tests on every push.

Dataset: Online Retail II, UCI Machine Learning Repository (Chen, 2012), CC BY 4.0.
https://doi.org/10.24432/C5CG6D

## Project folders

| Path | What it is |
|---|---|
| `app.py` | Streamlit app (upload, run pipeline, results, charts) |
| `pipeline/cleaning.py` | Cleaning rules in DuckDB SQL and the quality summary |
| `pipeline/storage.py` | S3 upload and download with boto3 |
| `tests/` | pytest tests and the seeded test file |
| `terraform/main.tf` | Creates the S3 bucket |
| `Dockerfile` | Packages the app |
| `.github/workflows/tests.yml` | GitHub Actions: runs the tests and builds the Docker image |
| `scripts/prepare_data.py` | Excel file to 1 full CSV and 25 monthly CSVs |
| `scripts/run_evaluation.py` | Measures the targets from the proposal |
| `notebooks/` | Sprint 1 exploration, manual cleaning baseline |

## Cleaning rules (in this order, a row gets the first rule it breaks)

1. `missing_required`: Invoice, StockCode, Quantity, Price or InvoiceDate is empty
2. `bad_type`: Quantity or Price is not a number, or InvoiceDate is not a date
3. `cancelled`: Invoice starts with "C"
4. `non_positive_quantity`: Quantity is 0 or less
5. `non_positive_price`: Price is 0 or less
6. `duplicate`: exact copy of an earlier row

Rows with a missing Customer ID are kept and flagged, because they are still real sales.
No row is lost: every rejected row is saved in a separate file with its reason.

## How to run it on Windows

Open the project folder in VS Code, then open a terminal (Terminal > New Terminal).
Type each command and press Enter.

### 1. Python environment (once)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

If `activate` gives a red "running scripts is disabled" error, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 2. Data

Put `online_retail_II.xlsx` (from the UCI zip) in the `data` folder, then:

```powershell
python scripts/prepare_data.py data/online_retail_II.xlsx
```

### 3. Tests

```powershell
pytest -v
```

### 4. Create the S3 bucket with Terraform

Put the AWS keys in this terminal (they are not saved in any file):

```powershell
$env:AWS_ACCESS_KEY_ID="your-access-key-id"
$env:AWS_SECRET_ACCESS_KEY="your-secret-access-key"
cd terraform
terraform init
terraform apply -var="bucket_name=sales-pipeline-raghu-2026"
cd ..
```

Type `yes` when asked. If the name is taken, add a few more numbers to it.

### 5. Settings file

Copy `.env.example` to a new file called `.env` and fill in the keys and the bucket name.
Never upload `.env` to GitHub (it is already in `.gitignore`).

### 6. Run the app

```powershell
streamlit run app.py
```

Upload a file from `data/monthly`, click **Run pipeline**.

### 7. Run the evaluation with S3

```powershell
python scripts/run_evaluation.py --s3
```

Results are saved in `results/evaluation_results.json` and `results/monthly_results.csv`.

### 8. Run the app in Docker

Docker Desktop must be open.

```powershell
docker build -t sales-pipeline .
docker run -p 8501:8501 --env-file .env sales-pipeline
```

Open http://localhost:8501 in the browser.

### 9. Delete the bucket after the demo

```powershell
cd terraform
terraform destroy -var="bucket_name=sales-pipeline-raghu-2026"
```
