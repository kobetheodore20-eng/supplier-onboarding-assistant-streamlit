from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Tuple, Union

from src.mapping.mapper import evidence_by_field
from src.models.schemas import AribaAnswerPack, ProposedAnswer, ReviewedAnswer, SupplierAttestation


ATTESTATION_TEXT = "I confirm that I have reviewed the information above and that the submitted information is accurate to the best of my knowledge."


def build_answer_pack(
    questionnaire_version: str,
    proposals: list[ProposedAnswer],
    final_answers: dict[str, str],
    attested: bool,
    attested_by: str = "",
) -> AribaAnswerPack:
    attestation = SupplierAttestation(
        confirmed=attested,
        attestation_text=ATTESTATION_TEXT,
        attested_by=attested_by,
        attested_at=datetime.now(timezone.utc).isoformat(),
    )
    reviewed = [
        ReviewedAnswer(**proposal.model_dump(), final_answer=final_answers.get(proposal.field_id, proposal.proposed_answer))
        for proposal in proposals
    ]
    return AribaAnswerPack(
        questionnaire_version=questionnaire_version,
        answers=reviewed,
        evidence=evidence_by_field(proposals),
        supplier_attestation=attestation,
        audit_trail=[
            {"timestamp": datetime.now(timezone.utc).isoformat(), "event": "Assistant prepared answers from supplier documents"},
            {"timestamp": datetime.now(timezone.utc).isoformat(), "event": "Supplier reviewed and confirmed answers"},
        ],
    )


def answer_pack_json_bytes(pack: AribaAnswerPack) -> bytes:
    return pack.model_dump_json(indent=2).encode("utf-8")


def review_summary_csv_text(pack: AribaAnswerPack) -> str:
    rows = []
    for answer in pack.answers:
        rows.append({
            "field_id": answer.field_id,
            "question_text": answer.question_text,
            "proposed_answer": answer.proposed_answer,
            "final_answer": answer.final_answer,
            "confidence": answer.confidence,
            "source_document": answer.source_document,
            "source_location": answer.source_location,
            "requires_supplier_review": answer.requires_supplier_review,
        })
    if not rows:
        return ""
    output = []
    header = list(rows[0].keys())
    output.append(",".join(header))
    for row in rows:
        output.append(",".join(_csv_escape(row[key]) for key in header))
    return "\n".join(output) + "\n"


def write_review_summary_csv(pack: AribaAnswerPack, path: Union[str, Path]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["field_id", "question_text", "proposed_answer", "final_answer", "confidence", "source_document", "source_location", "requires_supplier_review"])
        writer.writeheader()
        for answer in pack.answers:
            writer.writerow({
                "field_id": answer.field_id,
                "question_text": answer.question_text,
                "proposed_answer": answer.proposed_answer,
                "final_answer": answer.final_answer,
                "confidence": answer.confidence,
                "source_document": answer.source_document,
                "source_location": answer.source_location,
                "requires_supplier_review": answer.requires_supplier_review,
            })
    return path


def build_mock_agent_run(pack: AribaAnswerPack, submission_id: str) -> list[dict[str, Any]]:
    answered = [answer for answer in pack.answers if answer.final_answer]
    evidence_linked = [answer for answer in answered if answer.source_document]
    review_required = [answer for answer in pack.answers if answer.requires_supplier_review]
    return [
        {
            "step": "Start secure handoff",
            "status": "completed",
            "detail": "Started the submission handoff.",
        },
        {
            "step": "Check your confirmation",
            "status": "completed",
            "detail": f"Confirmation recorded for {pack.supplier_attestation.attested_by or 'supplier reviewer'}.",
        },
        {
            "step": "Open supplier workspace",
            "status": "completed",
            "detail": "Opened the supplier onboarding workspace.",
        },
        {
            "step": "Open questionnaire",
            "status": "completed",
            "detail": "Opened the supplier onboarding questionnaire.",
        },
        {
            "step": "Fill answers",
            "status": "completed",
            "detail": f"Placed {len(answered)} reviewed answers into the questionnaire.",
        },
        {
            "step": "Link sources",
            "status": "completed",
            "detail": f"Linked source references for {len(evidence_linked)} answers.",
        },
        {
            "step": "Check required fields",
            "status": "completed",
            "detail": f"Checked required answers and {len(review_required)} reviewed fields.",
        },
        {
            "step": "Create receipt",
            "status": "completed",
            "detail": f"Created submission receipt {submission_id}.",
        },
    ]


def simulate_ariba_submission(pack: AribaAnswerPack, submissions_dir: Union[str, Path] = "submissions") -> Tuple[str, Path]:
    submissions_dir = Path(submissions_dir)
    submissions_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(submissions_dir.glob("ARIBA-POC-2026-*.json"))
    submission_id = f"ARIBA-POC-2026-{len(existing) + 1:04d}"
    agent_run = build_mock_agent_run(pack, submission_id)
    ariba_payload_preview = {
        "realm": "ALDI-SUD-DEMO-REALM",
        "api_family": "SAP Ariba Supplier Management",
        "operation": "set_supplier_questionnaire_answers",
        "supplier_id": pack.supplier_id,
        "questionnaire_version": pack.questionnaire_version,
        "answer_count": len(pack.answers),
        "attestation_confirmed": pack.supplier_attestation.confirmed,
    }
    payload = {
        "submission_id": submission_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mock_destination": "SAP Ariba Supplier Lifecycle and Performance",
        "note": "Preview environment only. No live SAP system was contacted.",
        "workflow_agent": {
            "agent_name": "Ariba Submission Assistant",
            "mode": "preview_environment",
            "steps": agent_run,
        },
        "ariba_payload_preview": ariba_payload_preview,
        "answer_pack": json.loads(pack.model_dump_json()),
    }
    path = submissions_dir / f"{submission_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return submission_id, path


def _csv_escape(value) -> str:
    text = str(value).replace('"', '""')
    if any(char in text for char in [",", "\n", '"']):
        return f'"{text}"'
    return text
