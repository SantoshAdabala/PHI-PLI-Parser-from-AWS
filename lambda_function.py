"""AWS Lambda handler — triggered by S3 PutObject events.

Triggered by: S3 bucket notification on s3://santosh-ccda-fhir-csv (prefix: exclude data/)
Action: Scans for PII, redacts the file, saves cleaned copy to s3://{bucket}/data/{key}
"""

from __future__ import annotations

import json
import logging
import urllib.parse

import boto3

from src.app.fhir_csv import bundle_to_csv
from src.app.parser import redact, scan

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")


def handler(event: dict, context: object) -> dict:
    results = []

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        # Skip files already in the data/ prefix to avoid infinite loop
        if key.startswith("data/"):
            logger.info("Skipping already-processed file: s3://%s/%s", bucket, key)
            continue

        logger.info("Processing s3://%s/%s", bucket, key)

        # Download
        response = s3.get_object(Bucket=bucket, Key=key)
        body = response["Body"].read().decode("utf-8")
        data = json.loads(body)

        # Scan + redact
        pii_paths = scan(data)
        cleaned = redact(data)

        # Convert redacted bundle to CSV and save to data/<stem>.csv
        stem = key.split("/")[-1].removesuffix(".json")
        dest_key = f"data/{stem}.csv"
        csv_content = bundle_to_csv(cleaned)
        s3.put_object(
            Bucket=bucket,
            Key=dest_key,
            Body=csv_content.encode("utf-8"),
            ContentType="text/csv",
        )

        logger.info(
            "Saved CSV to s3://%s/%s — %d PII fields redacted",
            bucket, dest_key, len(pii_paths),
        )
        results.append({
            "source": f"s3://{bucket}/{key}",
            "saved_to": f"s3://{bucket}/{dest_key}",
            "pii_total": len(pii_paths),
            "pii_paths": pii_paths,
        })

    return {"statusCode": 200, "body": results}
