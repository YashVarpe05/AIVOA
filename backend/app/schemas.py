from __future__ import annotations

import re
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProductType(StrEnum):
    API = "API"
    FDF = "FDF"
    UNKNOWN = "Unknown"


class Severity(StrEnum):
    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"
    UNKNOWN = "Unknown"


class ComplaintData(BaseModel):
    """Controlled complaint record.

    Dates remain strings because complaint sources often provide partial dates
    such as "March 2028"; the source fidelity is preferable to inventing a day.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    complaint_reference: str | None = None
    received_date: str | None = None
    complaint_source: str | None = None
    received_via: str | None = None

    customer_name: str | None = None
    contact_person: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    customer_address: str | None = None
    market_country: str | None = None

    product_type: ProductType = ProductType.UNKNOWN
    product_name: str | None = None
    brand_name: str | None = None
    dosage_form: str | None = None
    product_strength: str | None = None
    grade: str | None = None
    batch_number: str | None = None
    manufacturing_date: str | None = None
    expiry_date: str | None = None
    retest_date: str | None = None
    pack_size: str | None = None
    packaging_type: str | None = None

    complaint_category: str | None = None
    complaint_description: str | None = None
    discovery_date: str | None = None
    discovery_location: str | None = None
    affected_quantity: float | None = Field(default=None, ge=0)
    quantity_unit: str | None = None
    number_of_containers: int | None = Field(default=None, ge=1)
    storage_conditions: str | None = None
    patient_exposure: bool | None = None
    adverse_event_reported: bool | None = None
    medical_outcome: str | None = None
    sample_available: bool | None = None
    photos_available: bool | None = None
    initial_action: str | None = None
    originating_site_block: str | None = None
    impacted_non_product_materials: str | None = None
    source_filename: str | None = None

    status: str = "AI draft - QA review required"

    @field_validator(
        "customer_email",
        "customer_phone",
        "product_name",
        "batch_number",
        "complaint_description",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ComplaintPatch(BaseModel):
    """All-optional patch returned by extraction; absent means preserve."""

    # Provider JSON occasionally repeats non-patch fields such as ``status:
    # null`` from the controlled-record context. Ignoring those keys is safer
    # than failing intake; only explicitly declared complaint fields can ever
    # reach apply_patch.
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    complaint_reference: str | None = None
    received_date: str | None = None
    complaint_source: str | None = None
    received_via: str | None = None
    customer_name: str | None = None
    contact_person: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    customer_address: str | None = None
    market_country: str | None = None
    product_type: ProductType | None = None
    product_name: str | None = None
    brand_name: str | None = None
    dosage_form: str | None = None
    product_strength: str | None = None
    grade: str | None = None
    batch_number: str | None = None
    manufacturing_date: str | None = None
    expiry_date: str | None = None
    retest_date: str | None = None
    pack_size: str | None = None
    packaging_type: str | None = None
    complaint_category: str | None = None
    complaint_description: str | None = None
    discovery_date: str | None = None
    discovery_location: str | None = None
    affected_quantity: float | None = Field(default=None, ge=0)
    quantity_unit: str | None = None
    number_of_containers: int | None = Field(default=None, ge=1)
    storage_conditions: str | None = None
    patient_exposure: bool | None = None
    adverse_event_reported: bool | None = None
    medical_outcome: str | None = None
    sample_available: bool | None = None
    photos_available: bool | None = None
    initial_action: str | None = None
    originating_site_block: str | None = None
    impacted_non_product_materials: str | None = None
    source_filename: str | None = None

    @model_validator(mode="before")
    @classmethod
    def normalise_provider_value_shapes(cls, value: Any) -> Any:
        """Accept common, unambiguous structured-output shape variations."""

        if not isinstance(value, dict):
            return value
        data = dict(value)

        raw_quantity = data.get("affected_quantity")
        if isinstance(raw_quantity, str):
            quantity_match = re.match(
                r"^\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*([A-Za-z%]+)?",
                raw_quantity,
            )
            if quantity_match:
                data["affected_quantity"] = float(
                    quantity_match.group(1).replace(",", "")
                )
                if quantity_match.group(2) and not data.get("quantity_unit"):
                    data["quantity_unit"] = quantity_match.group(2).lower()

        raw_containers = data.get("number_of_containers")
        if isinstance(raw_containers, str):
            container_match = re.match(
                r"^\s*(\d+|one|two|three|four|five)\b\s*(.*)$",
                raw_containers,
                re.IGNORECASE,
            )
            if container_match:
                word_counts = {
                    "one": 1,
                    "two": 2,
                    "three": 3,
                    "four": 4,
                    "five": 5,
                }
                count = container_match.group(1).lower()
                data["number_of_containers"] = (
                    int(count) if count.isdigit() else word_counts[count]
                )
                packaging = container_match.group(2).strip(" \t,.;:-")
                if packaging and not data.get("packaging_type"):
                    packaging = re.sub(
                        r"^HDP\b", "HDPE", packaging, flags=re.IGNORECASE
                    )
                    data["packaging_type"] = packaging
        return data


class RootCauseRecommendation(BaseModel):
    hypothesis: str
    evidence_to_check: list[str]
    confidence: Literal["low", "medium", "high"] = "low"
    disclaimer: str = "Investigation hypothesis - not a confirmed root cause."


class CapaRecommendation(BaseModel):
    action_type: Literal["correction", "corrective", "preventive"]
    action: str
    owner_role: str
    effectiveness_check: str


class RiskAssessment(BaseModel):
    complaint_summary: str = ""
    provisional_severity: Severity = Severity.UNKNOWN
    confidence: Literal["low", "medium", "high"] = "low"
    patient_harm: str
    likelihood_or_extent: str
    detectability: str
    exposure_status: str
    uncertainty: str
    rationale: list[str]
    next_action: str
    immediate_actions: list[str]
    qa_review_required: bool = True
    pv_referral: Literal["yes", "no", "needs review"] = "needs review"
    regulatory_review: Literal["needs RA review", "not indicated yet"] = (
        "not indicated yet"
    )
    recall_assessment: Literal["needs authorised human review", "not indicated yet"] = (
        "not indicated yet"
    )
    root_cause_recommendations: list[RootCauseRecommendation] = Field(
        default_factory=list
    )
    capa_recommendations: list[CapaRecommendation] = Field(default_factory=list)
    disclaimer: str = "AI recommendation for QA review; not a regulatory or batch-disposition decision."


class CompletenessResult(BaseModel):
    score: int = Field(ge=0, le=100)
    status: Literal["ready_for_qa_triage", "needs_information", "insufficient"]
    present_fields: list[str]
    missing_required: list[str]
    missing_recommended: list[str]
    follow_up_questions: list[str]
    note: str = "Missing information does not prevent complaint intake; obtain it during follow-up."


class DuplicateCandidate(BaseModel):
    complaint_id: int
    complaint_number: str
    similarity: float = Field(ge=0, le=1)
    reasons: list[str]
    product_name: str | None = None
    batch_number: str | None = None
    complaint_category: str | None = None
    status: str


class FieldChange(BaseModel):
    field: str
    before: Any | None = None
    after: Any | None = None
    source: Literal["explicit", "derived", "inferred"] = "explicit"


class GraphTraceStep(BaseModel):
    node: str
    status: Literal["completed", "skipped", "fallback"]
    summary: str


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=60_000)


class CopilotResponse(BaseModel):
    session_id: str
    complaint: ComplaintData
    assessment: RiskAssessment
    completeness: CompletenessResult
    duplicates: list[DuplicateCandidate]
    changes: list[FieldChange]
    assistant_message: str
    trace: list[GraphTraceStep]
    mode: Literal["demo", "groq", "groq_fallback"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    database: str
    ai_mode: Literal["demo", "groq"]
    model: str


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    source_filename: str | None
    created_at: datetime


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    field_name: str | None
    before_value: Any | None
    after_value: Any | None
    reason: str | None
    actor: str
    event_data: dict[str, Any]
    created_at: datetime


class SavedComplaint(BaseModel):
    id: int
    complaint_number: str
    session_id: str
    version: int
    status: str
    complaint: ComplaintData
    assessment: RiskAssessment
    completeness: CompletenessResult
    created_at: datetime
    updated_at: datetime


class SavedComplaintSummary(BaseModel):
    id: int
    complaint_number: str
    session_id: str
    status: str
    version: int
    customer_name: str | None
    product_name: str | None
    batch_number: str | None
    severity: Severity
    completeness_score: int
    updated_at: datetime
