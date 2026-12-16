# storage.py
# Upload and download files to the S3 bucket with boto3.
# The bucket has two folders: raw/ for original files and processed/ for results.
#
# Settings come from the .env file (never from the code):
#   BUCKET_NAME, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION

import io
import os
import json
import boto3


def get_bucket():
    bucket = os.getenv("BUCKET_NAME")
    if not bucket:
        raise ValueError("BUCKET_NAME is not set. Add it to your .env file.")
    return bucket


def get_client():
    region = os.getenv("AWS_DEFAULT_REGION", "eu-central-1")
    return boto3.client("s3", region_name=region)


def upload_raw(file_bytes, file_name):
    """Save the original uploaded file in raw/ and return its key."""
    key = "raw/" + file_name
    get_client().put_object(Bucket=get_bucket(), Key=key, Body=file_bytes)
    return key


def download_file(key):
    """Read a file from S3 and return it as a bytes buffer."""
    obj = get_client().get_object(Bucket=get_bucket(), Key=key)
    return io.BytesIO(obj["Body"].read())


def save_results(clean_df, rejected_df, summary, file_name):
    """Write the clean file, rejected rows and quality summary to processed/."""
    s3 = get_client()
    bucket = get_bucket()
    base = file_name.replace(".csv", "")

    keys = {
        "clean": "processed/" + base + "_clean.csv",
        "rejected": "processed/" + base + "_rejected.csv",
        "summary": "processed/" + base + "_quality_summary.json",
    }
    s3.put_object(Bucket=bucket, Key=keys["clean"],
                  Body=clean_df.to_csv(index=False).encode("utf-8"))
    s3.put_object(Bucket=bucket, Key=keys["rejected"],
                  Body=rejected_df.to_csv(index=False).encode("utf-8"))
    s3.put_object(Bucket=bucket, Key=keys["summary"],
                  Body=json.dumps(summary, indent=2).encode("utf-8"))
    return keys


def list_files(folder):
    """List the file names in raw/ or processed/."""
    resp = get_client().list_objects_v2(Bucket=get_bucket(), Prefix=folder + "/")
    names = []
    for item in resp.get("Contents", []):
        names.append(item["Key"])
    return names
