from __future__ import annotations

from pathlib import Path

import pytest

from src.extractors.file_extractor import extract_path
from src.mapping.mapper import build_canonical_data, map_to_questionnaire
from src.models.schemas import load_questionnaire
from src.sample_data import ensure_sample_documents
from src.submission.answer_pack import build_answer_pack, build_mock_agent_run, simulate_ariba_submission


ROOT = Path(__file__).resolve().parents[1]
QUESTIONNAIRE = ROOT / "data/questionnaires/ariba_supplier_onboarding_v1.json"
SAMPLES = ROOT / "sample_documents"
ensure_sample_documents(SAMPLES)


def test_questionnaire_schema_loading():
    questionnaire = load_questionnaire(QUESTIONNAIRE)
    assert questionnaire.version == "2026.1"
    assert 25 <= len(questionnaire.fields) <= 40
    assert all(field.field_id and field.question_text for field in questionnaire.fields)


def test_file_extraction_from_samples():
    csv_doc = extract_path(SAMPLES / "sample_supplier_profile.csv")
    txt_doc = extract_path(SAMPLES / "sample_insurance.txt")
    xlsx_doc = extract_path(SAMPLES / "sample_product_spec.xlsx")
    keys = {item.key for doc in [csv_doc, txt_doc, xlsx_doc] for item in doc.items}
    assert "company_name" in keys
    assert "vat_number" in keys
    assert "coverage_amount" in keys
    assert "product_name" in keys


def test_answer_pack_generation_with_attestation():
    questionnaire = load_questionnaire(QUESTIONNAIRE)
    docs = [extract_path(path) for path in SAMPLES.glob("*") if path.suffix.lower() in {".csv", ".xlsx", ".txt"}]
    canonical = build_canonical_data(docs)
    proposals = map_to_questionnaire(canonical, questionnaire)
    final_answers = {proposal.field_id: proposal.proposed_answer for proposal in proposals}
    pack = build_answer_pack(questionnaire.version, proposals, final_answers, attested=True, attested_by="Test Reviewer")
    assert pack.supplier_attestation.confirmed is True
    assert any(answer.field_id == "legal.company_name" and answer.final_answer for answer in pack.answers)


def test_attestation_required_before_export():
    questionnaire = load_questionnaire(QUESTIONNAIRE)
    proposals = map_to_questionnaire(build_canonical_data([]), questionnaire)
    with pytest.raises(ValueError):
        build_answer_pack(questionnaire.version, proposals, {}, attested=False)


def test_submission_file_creation(tmp_path):
    questionnaire = load_questionnaire(QUESTIONNAIRE)
    proposals = map_to_questionnaire(build_canonical_data([]), questionnaire)
    pack = build_answer_pack(questionnaire.version, proposals, {}, attested=True, attested_by="Test Reviewer")
    submission_id, path = simulate_ariba_submission(pack, tmp_path)
    assert submission_id == "ARIBA-POC-2026-0001"
    assert path.exists()
    payload = path.read_text(encoding="utf-8")
    assert "Preview environment only" in payload
    assert "Ariba Submission Assistant" in payload


def test_mock_agent_run_contains_enter_answers_step():
    questionnaire = load_questionnaire(QUESTIONNAIRE)
    proposals = map_to_questionnaire(build_canonical_data([]), questionnaire)
    pack = build_answer_pack(questionnaire.version, proposals, {}, attested=True, attested_by="Test Reviewer")
    steps = build_mock_agent_run(pack, "ARIBA-POC-2026-9999")
    assert any(step["step"] == "Fill answers" for step in steps)
    assert all(step["status"] == "completed" for step in steps)
