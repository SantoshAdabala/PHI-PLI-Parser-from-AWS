"""Routes for parsing PII/PLI from S3 JSON files."""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.app.fhir_csv import bundle_to_csv
from src.app.parser import redact, scan
from src.common.aws import get_s3_client
from src.common.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/parse", tags=["parse"])


def _default_bucket() -> str:
    return get_settings().s3_bucket


class ParseRequest(BaseModel):
    bucket: str = Field(default_factory=_default_bucket, description="S3 bucket name")
    key: str = Field(..., description="S3 object key (must be a .json file)")


class ScanResult(BaseModel):
    bucket: str
    key: str
    pii_paths: list[str] = Field(description="JSON paths where PII/PLI was detected")
    total: int


class ParseResult(BaseModel):
    bucket: str
    key: str
    redacted: dict[str, Any] | list[Any] = Field(description="Redacted JSON document")
    pii_paths: list[str] = Field(description="JSON paths that were redacted")
    total: int


class SaveResult(BaseModel):
    bucket: str
    key: str
    saved_to: str = Field(description="S3 key where the redacted file was saved")
    pii_paths: list[str] = Field(description="JSON paths that were redacted")
    total: int


def _fetch_json(bucket: str, key: str) -> Any:
    s3 = get_s3_client()
    try:
        response = s3.get_object(Bucket=bucket, Key=key)
        body = response["Body"].read().decode("utf-8")
        return json.loads(body)
    except s3.exceptions.NoSuchKey:
        raise HTTPException(status_code=404, detail=f"Key not found: s3://{bucket}/{key}")
    except s3.exceptions.NoSuchBucket:
        raise HTTPException(status_code=404, detail=f"Bucket not found: {bucket}")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"File is not valid JSON: {exc}")
    except Exception as exc:
        logger.exception("Unexpected error fetching s3://%s/%s", bucket, key)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/scan", response_model=ScanResult, summary="Detect PII/PLI without redacting")
def scan_file(req: ParseRequest) -> ScanResult:
    """List all JSON paths in the file that contain PII or PLI — no data is modified."""
    data = _fetch_json(req.bucket, req.key)
    paths = scan(data)
    logger.info("Scanned s3://%s/%s — %d PII paths found", req.bucket, req.key, len(paths))
    return ScanResult(bucket=req.bucket, key=req.key, pii_paths=paths, total=len(paths))


@router.post("/redact", response_model=ParseResult, summary="Redact PII/PLI and return sanitised JSON")
def redact_file(req: ParseRequest) -> ParseResult:
    """Download the JSON file from S3, redact all PII/PLI fields, and return the sanitised document."""
    data = _fetch_json(req.bucket, req.key)
    paths = scan(data)
    cleaned = redact(data)
    logger.info("Redacted s3://%s/%s — %d fields redacted", req.bucket, req.key, len(paths))
    return ParseResult(
        bucket=req.bucket,
        key=req.key,
        redacted=cleaned,
        pii_paths=paths,
        total=len(paths),
    )


@router.post("/redact-and-save", response_model=SaveResult, summary="Redact PII/PLI and save cleaned CSV to S3")
def redact_and_save(req: ParseRequest) -> SaveResult:
    """Redact all PII/PLI from a FHIR JSON file in S3 and save a cleaned CSV to {bucket}/data/{stem}.csv."""
    data = _fetch_json(req.bucket, req.key)
    paths = scan(data)
    cleaned = redact(data)

    stem = req.key.split("/")[-1].removesuffix(".json")
    dest_key = f"data/{stem}.csv"
    csv_content = bundle_to_csv(cleaned)

    s3 = get_s3_client()
    try:
        s3.put_object(
            Bucket=req.bucket,
            Key=dest_key,
            Body=csv_content.encode("utf-8"),
            ContentType="text/csv",
        )
    except Exception as exc:
        logger.exception("Error saving CSV to s3://%s/%s", req.bucket, dest_key)
        raise HTTPException(status_code=500, detail=str(exc))

    logger.info(
        "Saved CSV s3://%s/%s -> s3://%s/%s (%d fields redacted)",
        req.bucket, req.key, req.bucket, dest_key, len(paths),
    )
    return SaveResult(bucket=req.bucket, key=req.key, saved_to=dest_key, pii_paths=paths, total=len(paths))


@router.get("/list", summary="List JSON files in a bucket")
def list_files(bucket: str = _default_bucket(), prefix: str = "") -> dict[str, Any]:
    """List all .json object keys in an S3 bucket (optionally filtered by prefix)."""
    s3 = get_s3_client()
    try:
        paginator = s3.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                if obj["Key"].endswith(".json"):
                    keys.append(obj["Key"])
        return {"bucket": bucket, "prefix": prefix, "keys": keys, "total": len(keys)}
    except Exception as exc:
        logger.exception("Error listing bucket %s", bucket)
        raise HTTPException(status_code=500, detail=str(exc))
