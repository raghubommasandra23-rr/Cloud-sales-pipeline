# test_storage.py
# Tests the S3 code against a fake S3 (moto), so GitHub Actions
# can run it without real AWS keys and without any cost.

import os
import json
import boto3
from moto import mock_aws

from pipeline import storage
from pipeline.cleaning import read_sales_file, clean_data


def setup_fake_bucket():
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "eu-central-1"
    os.environ["BUCKET_NAME"] = "test-sales-bucket"
    s3 = boto3.client("s3", region_name="eu-central-1")
    s3.create_bucket(Bucket="test-sales-bucket",
                     CreateBucketConfiguration={"LocationConstraint": "eu-central-1"})


@mock_aws
def test_upload_clean_and_save_to_processed():
    setup_fake_bucket()
    with open("tests/data/seeded_errors.csv", "rb") as f:
        data = f.read()

    key = storage.upload_raw(data, "seeded_errors.csv")
    assert key == "raw/seeded_errors.csv"

    df = read_sales_file(storage.download_file(key))
    clean, rejected, summary = clean_data(df)
    keys = storage.save_results(clean, rejected, summary, "seeded_errors.csv")

    processed = storage.list_files("processed")
    assert keys["clean"] in processed
    assert keys["rejected"] in processed
    assert keys["summary"] in processed

    saved = json.load(storage.download_file(keys["summary"]))
    assert saved["rows_rejected"] == 100
