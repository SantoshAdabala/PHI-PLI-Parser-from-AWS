"""Flatten a FHIR Bundle into a cleaned CSV with one row per clinical resource."""

from __future__ import annotations

import csv
import io
from typing import Any

REDACTED = "***REDACTED***"

# Only keep resource types with meaningful clinical data
INCLUDE_RESOURCE_TYPES = {
    "Patient",
    "Encounter",
    "Condition",
    "Observation",
    "Procedure",
    "MedicationRequest",
    "Immunization",
    "DiagnosticReport",
    "AllergyIntolerance",
    "Claim",
}

# Resource types where empty code+display is acceptable (they carry data in other columns)
ALLOW_NO_CODE = {"Patient", "Encounter", "Claim"}

COLUMNS = [
    "resource_type",
    "resource_id",
    "patient_id",
    "status",
    "category",
    "code",
    "display",
    "date_start",
    "date_end",
    "value",
    "unit",
    "encounter_id",
]


def _safe(obj: Any, *keys: str, default: str = "") -> str:
    cur = obj
    for k in keys:
        if cur is None:
            return default
        if isinstance(cur, list):
            cur = cur[0] if cur else None
        if isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return default
    if cur is None:
        return default
    if isinstance(cur, list):
        cur = cur[0] if cur else default
    return str(cur)


def _code_display(resource: dict, field: str = "code") -> tuple[str, str]:
    block = resource.get(field, {})
    if isinstance(block, dict):
        coding = block.get("coding", [{}])[0] if block.get("coding") else {}
        code = coding.get("code", "")
        display = coding.get("display", block.get("text", ""))
        return code, display
    return "", ""


def _period(resource: dict, field: str = "period") -> tuple[str, str]:
    p = resource.get(field, {})
    if isinstance(p, dict):
        return p.get("start", ""), p.get("end", "")
    return "", ""


def _patient_ref(resource: dict) -> str:
    ref = resource.get("subject", resource.get("patient", {}))
    if isinstance(ref, dict):
        return ref.get("reference", "").replace("urn:uuid:", "")
    return ""


def _encounter_ref(resource: dict) -> str:
    enc = resource.get("encounter", {})
    if isinstance(enc, dict):
        return enc.get("reference", "").replace("urn:uuid:", "")
    return ""


def _flatten_resource(resource: dict) -> dict[str, str] | None:
    rt = resource.get("resourceType", "")

    if rt not in INCLUDE_RESOURCE_TYPES:
        return None

    row: dict[str, str] = {c: "" for c in COLUMNS}
    row["resource_type"] = rt
    row["resource_id"] = resource.get("id", "")
    row["patient_id"] = _patient_ref(resource)
    row["encounter_id"] = _encounter_ref(resource)
    row["status"] = resource.get("status", "")

    if rt == "Patient":
        row["patient_id"] = resource.get("id", "")
        row["status"] = REDACTED
        row["display"] = REDACTED   # name
        row["date_start"] = REDACTED  # birthDate
        row["category"] = REDACTED    # gender

    elif rt == "Encounter":
        code, display = _code_display(resource, "type")
        row["code"] = code
        row["display"] = display
        row["category"] = _safe(resource, "class", "code")
        row["date_start"], row["date_end"] = _period(resource)

    elif rt == "Condition":
        row["code"], row["display"] = _code_display(resource)
        row["category"] = _safe(resource, "category", "coding", "display")
        row["date_start"] = resource.get(
            "onsetDateTime",
            resource["onsetPeriod"].get("start", "") if isinstance(resource.get("onsetPeriod"), dict) else "",
        )
        row["date_end"] = resource.get("abatementDateTime", "")
        row["status"] = _safe(resource, "clinicalStatus", "coding", "code")

    elif rt == "Observation":
        row["code"], row["display"] = _code_display(resource)
        row["category"] = _safe(resource, "category", "coding", "display")
        row["date_start"] = resource.get("effectiveDateTime", "")
        vq = resource.get("valueQuantity", {})
        if vq:
            row["value"] = str(vq.get("value", ""))
            row["unit"] = vq.get("unit", vq.get("code", ""))
        elif "valueCodeableConcept" in resource:
            row["value"] = _safe(resource, "valueCodeableConcept", "text")
        elif "valueString" in resource:
            row["value"] = str(resource["valueString"])

    elif rt == "Procedure":
        row["code"], row["display"] = _code_display(resource)
        row["date_start"] = resource.get("performedDateTime", "")
        if isinstance(resource.get("performedPeriod"), dict):
            row["date_start"] = resource["performedPeriod"].get("start", "")
            row["date_end"] = resource["performedPeriod"].get("end", "")

    elif rt == "MedicationRequest":
        row["code"], row["display"] = _code_display(resource, "medicationCodeableConcept")
        row["date_start"] = resource.get("authoredOn", "")
        row["category"] = resource.get("intent", "")

    elif rt == "Immunization":
        row["code"], row["display"] = _code_display(resource, "vaccineCode")
        row["date_start"] = resource.get("occurrenceDateTime", "")

    elif rt == "DiagnosticReport":
        row["code"], row["display"] = _code_display(resource)
        row["category"] = _safe(resource, "category", "coding", "display")
        row["date_start"] = resource.get("effectiveDateTime", "")

    elif rt == "AllergyIntolerance":
        row["code"], row["display"] = _code_display(resource)
        row["date_start"] = resource.get("onsetDateTime", "")
        row["status"] = _safe(resource, "clinicalStatus", "coding", "code")

    elif rt == "Claim":
        row["date_start"], row["date_end"] = _period(resource, "billablePeriod")
        total = resource.get("total", {})
        if isinstance(total, dict):
            row["value"] = str(total.get("value", ""))
            row["unit"] = total.get("currency", "")
        _, row["category"] = _code_display(resource, "type")

    # Drop rows with no useful clinical data (empty code + display + value)
    if rt not in ALLOW_NO_CODE and not any([row["code"], row["display"], row["value"]]):
        return None

    return row


def bundle_to_csv(bundle: dict[str, Any]) -> str:
    """Convert a FHIR Bundle to a cleaned CSV (PII already redacted by caller)."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS)
    writer.writeheader()
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {})
        if not resource:
            continue
        row = _flatten_resource(resource)
        if row:
            writer.writerow(row)
    return buf.getvalue()
