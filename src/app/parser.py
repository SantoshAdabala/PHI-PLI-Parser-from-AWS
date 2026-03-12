"""PII / PLI detection and redaction for JSON documents (including FHIR/CCDA)."""

from __future__ import annotations

import re
from typing import Any

REDACTED = "***REDACTED***"

# Field names that are always redacted regardless of value.
# Normalized to snake_case for matching (see _normalize_key).
_PII_KEYS: set[str] = {
    # --- identity ---
    "name", "full_name", "fullname", "first_name", "firstname",
    "last_name", "lastname", "middle_name", "middlename",
    # FHIR HumanName parts
    "family", "given", "prefix", "suffix",
    # --- contact ---
    "email", "email_address", "emailaddress",
    "phone", "phone_number", "phonenumber", "mobile", "mobile_number",
    "fax", "fax_number",
    # FHIR ContactPoint array (system + value pairs)
    "telecom",
    # --- location ---
    "address", "street", "street_address", "line",
    "city", "state", "district",
    "zip", "zip_code", "zipcode", "postal_code", "postalcode", "country",
    # --- government / clinical IDs ---
    "ssn", "social_security", "social_security_number",
    "passport", "passport_number", "license", "license_number",
    "national_id", "tax_id", "tin",
    # FHIR Identifier array (MRN, NPI, SSN, passport …)
    "identifier",
    # --- financial ---
    "credit_card", "card_number", "account_number", "bank_account",
    "routing_number", "iban", "cvv",
    # --- personal / demographic ---
    "dob", "date_of_birth", "dateofbirth", "birthday", "birth_date",
    # FHIR birthDate
    "birth_date",
    "gender", "race", "ethnicity", "religion", "nationality",
    # FHIR Patient extras
    "marital_status", "deceased_date_time", "deceased_boolean",
    "multiple_birth_boolean", "multiple_birth_integer",
    "photo", "contact",
    # --- credentials ---
    "password", "passwd", "secret", "token", "api_key", "apikey",
    # --- network ---
    "ip", "ip_address", "ipaddress", "mac_address", "macaddress",
}

# Regex patterns applied to string values when the key is not in _PII_KEYS
_PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email",       re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", re.I)),
    ("ssn",         re.compile(r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b")),
    ("credit_card", re.compile(r"\b(?:\d[ \-]?){13,16}\b")),
    ("phone_us",    re.compile(r"\b(?:\+1[\s\-]?)?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{4}\b")),
    ("ip_v4",       re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("passport",    re.compile(r"\b[A-Z]{1,2}\d{6,9}\b")),
    # FHIR date of birth (ISO 8601 date)
    ("date",        re.compile(r"\b\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])\b")),
]

_CAMEL_RE = re.compile(r"([A-Z])")


def _normalize_key(key: str) -> str:
    """Convert camelCase / kebab-case / spaces to snake_case lowercase.

    Examples:
        birthDate     -> birth_date
        postalCode    -> postal_code
        maritalStatus -> marital_status
        first-name    -> first_name
    """
    snake = _CAMEL_RE.sub(r"_\1", key).lower()
    return snake.replace("-", "_").replace(" ", "_").strip("_")


def _is_pii_key(key: str) -> bool:
    return _normalize_key(key) in _PII_KEYS


def _is_pii_value(value: str) -> bool:
    return any(pattern.search(value) for _, pattern in _PII_PATTERNS)


def redact(data: Any) -> Any:
    """Recursively redact PII/PLI from a parsed JSON structure."""
    if isinstance(data, dict):
        return {
            k: REDACTED if _is_pii_key(k) else redact(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [redact(item) for item in data]
    if isinstance(data, str) and _is_pii_value(data):
        return REDACTED
    return data


def scan(data: Any, path: str = "$") -> list[str]:
    """Return JSON paths of all detected PII/PLI fields (for audit / preview)."""
    findings: list[str] = []
    if isinstance(data, dict):
        for k, v in data.items():
            child_path = f"{path}.{k}"
            if _is_pii_key(k):
                findings.append(child_path)
            else:
                findings.extend(scan(v, child_path))
    elif isinstance(data, list):
        for i, item in enumerate(data):
            findings.extend(scan(item, f"{path}[{i}]"))
    elif isinstance(data, str) and _is_pii_value(data):
        findings.append(path)
    return findings
