# PLI / PII Parser

Parse and redact Personally Identifiable Information (PII) and Personal Life Information (PHI) from FHIR JSON files stored in AWS S3. Outputs a cleaned CSV containing only clinical data.

---

## Table of Contents

- [Overview](#overview)
- [How It Works](#how-it-works)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Running Locally](#running-locally)
- [AWS Lambda (Serverless)](#aws-lambda-serverless)
- [API Endpoints](#api-endpoints)
- [CSV Output Format](#csv-output-format)
- [Docker (LocalStack)](#docker-localstack)
- [Development](#development)
- [Testing](#testing)

---

## Overview

This service reads **HL7 FHIR Bundle** JSON files from the S3 bucket `santosh-ccda-fhir-csv`, detects and redacts PII/PLI fields, and writes a cleaned CSV to `s3://santosh-ccda-fhir-csv/data/<filename>.csv`.

It has two deployment modes:

| Mode                        | Description                                                                 |
| --------------------------- | --------------------------------------------------------------------------- |
| **FastAPI (local)**         | REST API at `localhost:8000` — useful for on-demand scanning and inspection |
| **AWS Lambda (serverless)** | Auto-triggered on every S3 upload — no server required                      |

---

## How It Works

1. A FHIR JSON file is uploaded to `s3://santosh-ccda-fhir-csv/`
2. PII/PLI fields are detected using key-name matching (`name`, `birthDate`, `address`, etc.) and regex patterns (SSN, email, phone, etc.)
3. Detected fields are replaced with `***REDACTED***`
4. The redacted FHIR bundle is flattened into a clean CSV with one row per clinical resource
5. The CSV is saved to `s3://santosh-ccda-fhir-csv/data/<stem>.csv`

---

## Project Structure

```
.
├── src/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── parser.py            # PII/PLI scan and redact logic
│   │   ├── fhir_csv.py          # FHIR Bundle → cleaned CSV flattener
│   │   └── routes/
│   │       └── parse.py         # API route handlers
│   └── common/
│       ├── aws.py               # Boto3 session & S3 client factory
│       ├── logging.py           # JSON / text logging setup
│       └── settings.py          # Pydantic settings (env vars / .env file)
├── lambda_function.py           # AWS Lambda handler (S3-triggered)
├── tests/
│   └── common/
│       └── test_settings.py
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yaml      # App + LocalStack stack
├── .pre-commit-config.yaml
├── Makefile
├── pyproject.toml
└── README.md
```

---

## Requirements

| Tool           | Minimum version               |
| -------------- | ----------------------------- |
| Python         | 3.13                          |
| AWS CLI        | v2                            |
| Docker         | 24 (optional, for LocalStack) |
| Docker Compose | v2 (optional)                 |
| make           | any                           |

---

## Quick Start

```bash
# 1. Clone the repo
git clone <repo-url>
cd PLI-PII-Parser-from-local-AWS

# 2. Create a virtual environment and install dependencies
python3 -m venv venv
venv/bin/pip install -e ".[dev]"

# 3. Configure AWS credentials (uses your default profile)
aws configure   # or export AWS_PROFILE=my-profile
```

---

## Configuration

All configuration is read from environment variables or a `.env` file in the project root.

| Variable            | Default                 | Description                                            |
| ------------------- | ----------------------- | ------------------------------------------------------ |
| `S3_BUCKET`         | `santosh-ccda-fhir-csv` | S3 bucket to read from and write to                    |
| `AWS_PROFILE`       | `None`                  | Named AWS profile to use                               |
| `AWS_REGION`        | `us-east-1`             | AWS region                                             |
| `S3_ENDPOINT_URL`   | `None`                  | Override S3 endpoint (e.g. LocalStack)                 |
| `APP_LOG_LEVEL`     | `INFO`                  | Log level: `DEBUG` `INFO` `WARNING` `ERROR` `CRITICAL` |
| `APP_LOG_FORMAT`    | `text`                  | Log format: `text` or `json`                           |
| `APP_LOGGER_PREFIX` | `src`                   | Root logger name for the application                   |

### Example `.env`

```dotenv
AWS_REGION=us-east-1
AWS_PROFILE=my-profile
S3_BUCKET=santosh-ccda-fhir-csv

APP_LOG_LEVEL=INFO
APP_LOG_FORMAT=text
```

---

## Running Locally

```bash
# Start the FastAPI server
venv/bin/uvicorn src.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Visit `http://localhost:8000/docs` to open the interactive Swagger UI.

> **Note:** The server uses your local `~/.aws/credentials` to talk to real AWS S3. Make sure your profile has `s3:GetObject` and `s3:PutObject` permissions on the bucket.

---

## AWS Lambda (Serverless)

The Lambda `pli-pii-parser` runs in `us-east-1` and is triggered automatically whenever a `.json` file is uploaded to `s3://santosh-ccda-fhir-csv/` (excluding the `data/` prefix).

### Deploy / Update

```bash
# Package the code
zip -r lambda.zip lambda_function.py src/ -x "src/**/__pycache__/*"

# Update the Lambda function code
aws lambda update-function-code \
  --function-name pli-pii-parser \
  --zip-file fileb://lambda.zip \
  --region us-east-1
```

### Trigger it manually (test)

Upload any FHIR JSON file to S3 — the Lambda fires automatically:

```bash
aws s3 cp myfile.json s3://santosh-ccda-fhir-csv/ --region us-east-1
```

The cleaned CSV will appear at:

```
s3://santosh-ccda-fhir-csv/data/myfile.csv
```

### View logs

```bash
aws logs tail /aws/lambda/pli-pii-parser --follow --region us-east-1
```

### IAM Role

The Lambda uses role `pli-pii-parser-lambda-role` with:

- `s3:GetObject` and `s3:PutObject` on `santosh-ccda-fhir-csv`
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

---

## API Endpoints

Base URL (local): `http://localhost:8000`

| Method | Path                     | Description                                     |
| ------ | ------------------------ | ----------------------------------------------- |
| `GET`  | `/health`                | Health check                                    |
| `GET`  | `/parse/list`            | List all `.json` files in the bucket            |
| `POST` | `/parse/scan`            | Detect PII/PLI paths without modifying the file |
| `POST` | `/parse/redact`          | Redact PII/PLI and return the sanitised JSON    |
| `POST` | `/parse/redact-and-save` | Redact PII/PLI and save the cleaned CSV to S3   |

### Example request body (POST endpoints)

```json
{
  "bucket": "santosh-ccda-fhir-csv",
  "key": "Abdul218_Harris789_b0a06ead-cc42-aa48-dad6-841d4aa679fa.json"
}
```

### Example scan response

```json
{
  "bucket": "santosh-ccda-fhir-csv",
  "key": "Abdul218_Harris789_...",
  "pii_paths": ["entry[0].resource.name", "entry[0].resource.birthDate", ...],
  "total": 42
}
```

---

## CSV Output Format

The output CSV has **12 columns** and one row per clinical resource. PII is redacted before flattening.

| Column          | Description                                          |
| --------------- | ---------------------------------------------------- |
| `resource_type` | FHIR resource type (e.g. `Observation`, `Condition`) |
| `resource_id`   | Unique resource UUID                                 |
| `patient_id`    | Patient UUID (redacted name/DOB stored separately)   |
| `status`        | Clinical status (e.g. `active`, `completed`)         |
| `category`      | Clinical category or encounter class                 |
| `code`          | SNOMED/LOINC/RxNorm code                             |
| `display`       | Human-readable code description                      |
| `date_start`    | Onset, effective, or authored date                   |
| `date_end`      | Abatement or period end date                         |
| `value`         | Observation value or claim total                     |
| `unit`          | Unit of measure or currency                          |
| `encounter_id`  | Associated encounter UUID                            |

**Included resource types:** `Patient`, `Encounter`, `Condition`, `Observation`, `Procedure`, `MedicationRequest`, `Immunization`, `DiagnosticReport`, `AllergyIntolerance`, `Claim`

**Patient PII fields** (`name`, `birthDate`, `gender`, `address`, `telecom`) are replaced with `***REDACTED***`.

---

## Docker (LocalStack)

For fully offline local development using [LocalStack](https://localstack.cloud/) as a mock S3:

```bash
# Start app + LocalStack
make up

# Tail logs
make logs

# Stop
make down
```

> The compose stack sets `S3_ENDPOINT_URL=http://localstack:4566` and uses fake credentials automatically. No real AWS access needed.

---

## Development

### Make targets

| Target           | Description                                               |
| ---------------- | --------------------------------------------------------- |
| `make init`      | Bootstrap venv, install all deps, set up pre-commit hooks |
| `make install`   | Install deps into the active venv                         |
| `make lint`      | Run `ruff check`                                          |
| `make format`    | Run `ruff format`                                         |
| `make typecheck` | Run `mypy`                                                |
| `make test`      | Run `pytest`                                              |
| `make check`     | Run lint + typecheck + tests in one shot                  |
| `make build`     | Build Docker images                                       |
| `make up`        | Start all Docker services                                 |
| `make down`      | Stop and remove containers                                |
| `make logs`      | Tail app container logs                                   |
| `make clean`     | Remove caches and build artifacts                         |

### Pre-commit hooks

Pre-commit runs automatically on every `git commit`:

- **pre-commit-hooks** — trailing whitespace, EOF, YAML/TOML validation, merge conflict detection, blocks commits to `main`
- **ruff** — lint + format
- **mypy** — type checking

---

## Testing

```bash
make test

# With coverage
pytest tests/ --cov=src --cov-report=term-missing
```

Tests live under `tests/` and mirror the `src/` layout.
