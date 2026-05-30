# PHI / PII Parser

Parse and redact Personally Identifiable Information (PII) and Personal Health Information (PHI) from FHIR JSON files stored in AWS S3. Outputs a cleaned CSV containing only clinical data.

---

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![AWS](https://img.shields.io/badge/AWS-S3%20%7C%20Lambda-FF9900?style=flat-square&logo=amazonaws&logoColor=white)](https://aws.amazon.com)
[![FHIR](https://img.shields.io/badge/HL7-FHIR%20Bundle-E91E63?style=flat-square)](https://hl7.org/fhir)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=flat-square&logo=pydantic&logoColor=white)](https://docs.pydantic.dev)
[![Docker](https://img.shields.io/badge/Docker-LocalStack-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)

[![Last Commit](https://img.shields.io/github/last-commit/SantoshAdabala/PHI-PII-Parser-from-AWS?style=flat-square&color=64748B)](https://github.com/SantoshAdabala/PHI-PII-Parser-from-AWS/commits/main)
[![Stars](https://img.shields.io/github/stars/SantoshAdabala/PHI-PII-Parser-from-AWS?style=flat-square&color=FBBF24)](https://github.com/SantoshAdabala/PHI-PII-Parser-from-AWS/stargazers)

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

This service reads **HL7 FHIR Bundle** JSON files from the S3 bucket `bucket-name`, detects and redacts PII/PHI fields, and writes a cleaned CSV to `s3://bucket-name/data/<filename>.csv`.

It has two deployment modes:

| Mode | Description |
| --- | --- |
| **FastAPI (local)** | REST API at `localhost:8000` — useful for on-demand scanning and inspection |
| **AWS Lambda (serverless)** | Auto-triggered on every S3 upload — no server required |

---

## How It Works

1. A FHIR JSON file is uploaded to `s3://bucket-name/`
2. The parser reads the Bundle, identifies Patient, Practitioner, and related resources
3. PII/PHI fields (name, DOB, address, SSN, contact info) are detected and redacted
4. Clinical data (diagnoses, medications, procedures) is extracted and written to CSV
5. The cleaned CSV is saved back to `s3://bucket-name/data/<filename>.csv`

---

## Quick Start

```bash
git clone https://github.com/SantoshAdabala/PHI-PII-Parser-from-AWS.git
cd PHI-PII-Parser-from-AWS
pip install -r requirements.txt
uvicorn src.main:app --reload
```

## Docker (LocalStack)

```bash
docker compose up
```

Spins up LocalStack with a pre-configured S3 bucket for local testing without AWS credentials.

## Testing

```bash
make test
```
