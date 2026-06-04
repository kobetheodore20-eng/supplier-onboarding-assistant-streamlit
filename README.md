# Supplier Submission Assistant

Local POC for an ALDI-style SAP Ariba supplier onboarding workflow.

## What The POC Proves

Suppliers can upload existing files, receive draft Ariba questionnaire answers with evidence, review and edit those answers, certify responsibility for accuracy, and export a structured Ariba Answer Pack. The goal is to change the supplier task from repetitive manual re-keying to review-and-confirm.

Strategic product note: this POC does not shift legal responsibility from supplier to ALDI. AI prepares the submission, the supplier certifies it, and Ariba remains the system of record.

## How To Run

```bash
./run_demo.sh
```

Or run the steps manually:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the local Streamlit URL shown in the terminal.

The demo works without an OpenAI API key using deterministic extraction rules. If `OPENAI_API_KEY` is present, the app attempts structured OpenAI extraction first and falls back to deterministic extraction if unavailable or invalid.

## Demo Walkthrough

1. Open the app.
2. Keep **Use included fake sample documents** checked.
3. Click **Process Documents**.
4. Review the canonical supplier data and evidence table.
5. Inspect draft Ariba answers by section.
6. Edit any answer in **Supplier Review**.
7. Enter a reviewer name and tick the attestation checkbox.
8. Click **Prepare Export Pack**.
9. Download `ariba_answer_pack.json` and `review_summary.csv`.
10. Click **Simulate Ariba Submission** to create a local mock submission file under `submissions/`.

## Architecture

The app is intentionally simple:

- `app.py`: Streamlit workflow.
- `src/extractors/`: local file extraction for PDF, XLSX, CSV, and TXT.
- `src/models/`: Pydantic schema definitions.
- `src/mapping/`: canonical supplier model creation and questionnaire mapping.
- `src/submission/`: answer pack export and mock submission creation.
- `data/questionnaires/`: mock Ariba questionnaire JSON.
- `sample_documents/`: fake supplier demo documents.
- `tests/`: basic regression tests.

Documents are first transformed into a canonical supplier model:

- `supplier_legal_entity`
- `supplier_site`
- `product`
- `certificates`
- `insurance`
- `packaging`
- `sustainability`
- `declarations`

Only then are answers mapped to Ariba questionnaire fields. Each proposed answer carries confidence, source document, source location, and short reasoning.

## What Is Mocked

- No real SAP Ariba connection.
- No real ALDI data.
- No production credentials.
- Mock questionnaire and local submission file only.
- Fake supplier, certificate, insurance, and product data.

## Real SAP Ariba, BTP, Or Joule Integration

A production-grade integration would require:

- Ariba Supplier Lifecycle and Performance API access or approved integration pattern.
- Authentication, authorization, tenant routing, and audit controls.
- BTP destination and connectivity setup where appropriate.
- Document storage, retention, encryption, and data residency design.
- Supplier identity and consent flow.
- Evidence traceability back to original uploaded documents.
- Human approval states aligned with supplier and buyer governance.
- Error handling for Ariba validation, rejected submissions, and change requests.
- Joule or AI assistant integration only as a guided workflow layer, not as the system of record.

## Risks And Controls

- Incorrect extraction: use confidence, evidence, and mandatory supplier review.
- Legal responsibility confusion: require explicit attestation before export or mock submission.
- Hallucinated answers: only map answers from extracted evidence; missing fields stay missing.
- Sensitive data exposure: this POC uses local files only and fake data.
- Integration risk: Ariba submission is simulated and writes a local JSON file.
- Auditability: answer packs include evidence and audit trail entries.

## 6-8 Week Enterprise Pilot Next Steps

1. Select 2-3 real supplier onboarding questionnaire variants.
2. Define a canonical supplier data model with procurement, legal, tax, compliance, and sustainability owners.
3. Build secure document ingestion and evidence storage.
4. Add robust table/PDF extraction and document classification.
5. Connect to approved Ariba sandbox APIs or integration middleware.
6. Add role-based supplier review, buyer review, and exception handling.
7. Measure cycle time reduction, completion quality, field-level confidence, and rework rate.
8. Run legal, security, privacy, and procurement governance reviews before wider rollout.

## Tests

```bash
pytest
```
