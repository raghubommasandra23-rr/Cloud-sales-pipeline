# main.tf
# Creates the one S3 bucket used by the pipeline.
# Run:  terraform init   then   terraform apply
# Delete everything after the demo:  terraform destroy

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  default = "eu-north-1"
}

variable "bucket_name" {
  description = "Bucket names must be unique in the whole world, e.g. sales-pipeline-raghu-2026"
  type        = string
}

resource "aws_s3_bucket" "sales" {
  bucket        = var.bucket_name
  force_destroy = true # lets terraform destroy remove it even if files are inside

  tags = {
    Project = "capstone-cloud-data-pipeline"
  }
}

# block all public access, the data stays private
resource "aws_s3_bucket_public_access_block" "sales" {
  bucket                  = aws_s3_bucket.sales.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# encrypt files at rest
resource "aws_s3_bucket_server_side_encryption_configuration" "sales" {
  bucket = aws_s3_bucket.sales.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# create the two folders
resource "aws_s3_object" "raw_folder" {
  bucket  = aws_s3_bucket.sales.id
  key     = "raw/"
  content = ""
}

resource "aws_s3_object" "processed_folder" {
  bucket  = aws_s3_bucket.sales.id
  key     = "processed/"
  content = ""
}

output "bucket_name" {
  value = aws_s3_bucket.sales.bucket
}
