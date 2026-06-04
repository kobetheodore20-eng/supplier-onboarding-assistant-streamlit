from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional, Union
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


Confidence = Literal["high", "medium", "low", "missing"]


class QuestionnaireField(BaseModel):
    field_id: str
    section: str
    question_text: str
    required: bool
    expected_type: str
    accepted_values: list[str] = Field(default_factory=list)
    requires_attachment: bool = False


class Questionnaire(BaseModel):
    questionnaire_id: str
    version: str
    title: str
    fields: list[QuestionnaireField]


class Evidence(BaseModel):
    source_document: str = ""
    source_location: str = ""
    snippet: str = ""


class ExtractedItem(BaseModel):
    key: str
    value: str
    source_document: str
    source_location: str
    snippet: str = ""
    confidence: Confidence = "medium"


class DocumentExtraction(BaseModel):
    filename: str
    file_type: str
    text: str = ""
    items: list[ExtractedItem] = Field(default_factory=list)
    tables: list[dict[str, Any]] = Field(default_factory=list)


class Certificate(BaseModel):
    certificate_type: str = ""
    valid_until: str = ""
    source_document: str = ""
    source_location: str = ""


class Insurance(BaseModel):
    provider: str = ""
    coverage_amount: str = ""
    expiry_date: str = ""


class CanonicalSupplierData(BaseModel):
    supplier_legal_entity: dict[str, str] = Field(default_factory=dict)
    supplier_site: dict[str, str] = Field(default_factory=dict)
    product: dict[str, str] = Field(default_factory=dict)
    certificates: list[Certificate] = Field(default_factory=list)
    insurance: Insurance = Field(default_factory=Insurance)
    packaging: dict[str, str] = Field(default_factory=dict)
    sustainability: dict[str, str] = Field(default_factory=dict)
    declarations: dict[str, str] = Field(default_factory=dict)
    evidence_by_key: dict[str, Evidence] = Field(default_factory=dict)


class ProposedAnswer(BaseModel):
    field_id: str
    question_text: str
    proposed_answer: str = ""
    confidence: Confidence
    source_document: str = ""
    source_location: str = ""
    reasoning_short: str
    requires_supplier_review: bool


class ReviewedAnswer(ProposedAnswer):
    final_answer: str = ""


class SupplierAttestation(BaseModel):
    confirmed: bool
    attestation_text: str
    attested_by: str = ""
    attested_at: Optional[str] = None

    @field_validator("confirmed")
    @classmethod
    def must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Supplier attestation is required before export or submission.")
        return value


class AribaAnswerPack(BaseModel):
    supplier_id: str = Field(default_factory=lambda: f"SUP-POC-{uuid4().hex[:8].upper()}")
    submission_timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    questionnaire_version: str
    answers: list[ReviewedAnswer]
    evidence: dict[str, Evidence]
    supplier_attestation: SupplierAttestation
    audit_trail: list[dict[str, str]]


def load_questionnaire(path: Union[str, Path]) -> Questionnaire:
    return Questionnaire.model_validate_json(Path(path).read_text(encoding="utf-8"))
