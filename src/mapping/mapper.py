from __future__ import annotations

from collections import defaultdict

from src.models.schemas import (
    CanonicalSupplierData,
    Certificate,
    DocumentExtraction,
    Evidence,
    ProposedAnswer,
    Questionnaire,
)


KEY_TO_CANONICAL = {
    "company_name": ("supplier_legal_entity", "company_name"),
    "trading_name": ("supplier_legal_entity", "trading_name"),
    "registration_number": ("supplier_legal_entity", "registration_number"),
    "legal_form": ("supplier_legal_entity", "legal_form"),
    "primary_contact_name": ("supplier_legal_entity", "primary_contact_name"),
    "primary_contact_email": ("supplier_legal_entity", "primary_contact_email"),
    "primary_contact_phone": ("supplier_legal_entity", "primary_contact_phone"),
    "street": ("supplier_legal_entity", "street"),
    "city": ("supplier_legal_entity", "city"),
    "postal_code": ("supplier_legal_entity", "postal_code"),
    "country": ("supplier_legal_entity", "country"),
    "vat_number": ("supplier_legal_entity", "vat_number"),
    "tax_residency_country": ("supplier_legal_entity", "tax_residency_country"),
    "factory_name": ("supplier_site", "factory_name"),
    "factory_address": ("supplier_site", "factory_address"),
    "country_of_origin": ("supplier_site", "country_of_origin"),
    "product_name": ("product", "product_name"),
    "category": ("product", "category"),
    "sku": ("product", "sku"),
    "ingredients_or_materials": ("product", "ingredients_or_materials"),
    "packaging_material": ("packaging", "material"),
    "recyclable": ("packaging", "recyclable"),
    "sustainability_policy": ("sustainability", "has_policy"),
    "carbon_reporting": ("sustainability", "carbon_reporting"),
    "no_child_labor": ("declarations", "no_child_labor"),
    "sanctions_compliance": ("declarations", "sanctions_compliance"),
    "data_accuracy_owner": ("declarations", "data_accuracy_owner"),
}


FIELD_TO_CANONICAL = {
    "legal.company_name": ("supplier_legal_entity", "company_name"),
    "legal.trading_name": ("supplier_legal_entity", "trading_name"),
    "legal.registration_number": ("supplier_legal_entity", "registration_number"),
    "legal.legal_form": ("supplier_legal_entity", "legal_form"),
    "contact.primary_contact_name": ("supplier_legal_entity", "primary_contact_name"),
    "contact.primary_contact_email": ("supplier_legal_entity", "primary_contact_email"),
    "contact.primary_contact_phone": ("supplier_legal_entity", "primary_contact_phone"),
    "address.street": ("supplier_legal_entity", "street"),
    "address.city": ("supplier_legal_entity", "city"),
    "address.postal_code": ("supplier_legal_entity", "postal_code"),
    "address.country": ("supplier_legal_entity", "country"),
    "tax.vat_number": ("supplier_legal_entity", "vat_number"),
    "tax.tax_residency_country": ("supplier_legal_entity", "tax_residency_country"),
    "site.factory_name": ("supplier_site", "factory_name"),
    "site.factory_address": ("supplier_site", "factory_address"),
    "site.country_of_origin": ("supplier_site", "country_of_origin"),
    "product.product_name": ("product", "product_name"),
    "product.category": ("product", "category"),
    "product.sku": ("product", "sku"),
    "product.ingredients_or_materials": ("product", "ingredients_or_materials"),
    "packaging.recyclable": ("packaging", "recyclable"),
    "packaging.material": ("packaging", "material"),
    "sustainability.has_policy": ("sustainability", "has_policy"),
    "sustainability.carbon_reporting": ("sustainability", "carbon_reporting"),
    "declarations.no_child_labor": ("declarations", "no_child_labor"),
    "declarations.sanctions_compliance": ("declarations", "sanctions_compliance"),
    "declarations.data_accuracy_owner": ("declarations", "data_accuracy_owner"),
}


def build_canonical_data(extractions: list[DocumentExtraction]) -> CanonicalSupplierData:
    canonical = CanonicalSupplierData()
    best_items = {}
    for extraction in extractions:
        for item in extraction.items:
            current = best_items.get(item.key)
            if current is None or _confidence_rank(item.confidence) > _confidence_rank(current.confidence):
                best_items[item.key] = item

    for key, item in best_items.items():
        if key in KEY_TO_CANONICAL:
            section, attr = KEY_TO_CANONICAL[key]
            getattr(canonical, section)[attr] = item.value
            canonical.evidence_by_key[f"{section}.{attr}"] = Evidence(
                source_document=item.source_document,
                source_location=item.source_location,
                snippet=item.snippet,
            )

    certificates = []
    for cert_type, key in [("BRCGS", "brcgs_valid_until"), ("IFS", "ifs_valid_until"), ("Organic", "organic_valid_until")]:
        if key in best_items:
            item = best_items[key]
            certificates.append(Certificate(certificate_type=cert_type, valid_until=item.value, source_document=item.source_document, source_location=item.source_location))
            canonical.evidence_by_key[f"certificates.{cert_type.lower()}.valid_until"] = Evidence(source_document=item.source_document, source_location=item.source_location, snippet=item.snippet)
    canonical.certificates = certificates

    if "insurance_provider" in best_items:
        item = best_items["insurance_provider"]
        canonical.insurance.provider = item.value
        canonical.evidence_by_key["insurance.provider"] = Evidence(source_document=item.source_document, source_location=item.source_location, snippet=item.snippet)
    if "coverage_amount" in best_items:
        item = best_items["coverage_amount"]
        canonical.insurance.coverage_amount = item.value
        canonical.evidence_by_key["insurance.coverage_amount"] = Evidence(source_document=item.source_document, source_location=item.source_location, snippet=item.snippet)
    if "insurance_expiry_date" in best_items:
        item = best_items["insurance_expiry_date"]
        canonical.insurance.expiry_date = item.value
        canonical.evidence_by_key["insurance.expiry_date"] = Evidence(source_document=item.source_document, source_location=item.source_location, snippet=item.snippet)

    if not canonical.supplier_legal_entity.get("tax_residency_country") and canonical.supplier_legal_entity.get("country"):
        canonical.supplier_legal_entity["tax_residency_country"] = canonical.supplier_legal_entity["country"]
        canonical.evidence_by_key["supplier_legal_entity.tax_residency_country"] = canonical.evidence_by_key.get("supplier_legal_entity.country", Evidence())
    return canonical


def map_to_questionnaire(canonical: CanonicalSupplierData, questionnaire: Questionnaire) -> list[ProposedAnswer]:
    proposals = []
    certificate_lookup = {cert.certificate_type.lower(): cert for cert in canonical.certificates}
    for field in questionnaire.fields:
        answer = ""
        evidence = Evidence()
        confidence = "missing"
        reasoning = "No reliable source was found in the uploaded documents."

        if field.field_id in FIELD_TO_CANONICAL:
            section, attr = FIELD_TO_CANONICAL[field.field_id]
            value = getattr(canonical, section).get(attr, "")
            answer, evidence = value, canonical.evidence_by_key.get(f"{section}.{attr}", Evidence())
        elif field.field_id == "insurance.provider":
            answer, evidence = canonical.insurance.provider, canonical.evidence_by_key.get("insurance.provider", Evidence())
        elif field.field_id == "insurance.coverage_amount":
            answer, evidence = canonical.insurance.coverage_amount, canonical.evidence_by_key.get("insurance.coverage_amount", Evidence())
        elif field.field_id == "insurance.expiry_date":
            answer, evidence = canonical.insurance.expiry_date, canonical.evidence_by_key.get("insurance.expiry_date", Evidence())
        elif field.field_id == "certificates.has_food_safety_certification":
            answer = "Yes" if any(cert.certificate_type in {"BRCGS", "IFS"} for cert in canonical.certificates) else ""
            if answer:
                cert = next(cert for cert in canonical.certificates if cert.certificate_type in {"BRCGS", "IFS"})
                evidence = Evidence(source_document=cert.source_document, source_location=cert.source_location, snippet=f"{cert.certificate_type} valid until {cert.valid_until}")
        elif field.field_id.startswith("certificates."):
            cert_name = field.field_id.split(".")[1]
            cert = certificate_lookup.get(cert_name)
            if cert:
                answer = cert.valid_until
                evidence = Evidence(source_document=cert.source_document, source_location=cert.source_location, snippet=f"{cert.certificate_type} valid until {cert.valid_until}")

        if answer:
            confidence = _answer_confidence(field, answer)
            reasoning = f"Selected from {evidence.source_document or 'uploaded evidence'} because it matched the requested {field.expected_type} field."

        if field.required and not answer:
            confidence = "missing"

        proposals.append(ProposedAnswer(
            field_id=field.field_id,
            question_text=field.question_text,
            proposed_answer=answer,
            confidence=confidence,
            source_document=evidence.source_document,
            source_location=evidence.source_location,
            reasoning_short=reasoning,
            requires_supplier_review=confidence in {"low", "missing"} or field.required or field.requires_attachment,
        ))
    return proposals


def evidence_by_field(proposals: list[ProposedAnswer]) -> dict[str, Evidence]:
    return {
        proposal.field_id: Evidence(
            source_document=proposal.source_document,
            source_location=proposal.source_location,
            snippet=proposal.reasoning_short,
        )
        for proposal in proposals
    }


def sectioned_answers(questionnaire: Questionnaire, proposals: list[ProposedAnswer]) -> dict[str, list[ProposedAnswer]]:
    sections = defaultdict(list)
    by_id = {proposal.field_id: proposal for proposal in proposals}
    for field in questionnaire.fields:
        if field.field_id in by_id:
            sections[field.section].append(by_id[field.field_id])
    return dict(sections)


def _confidence_rank(confidence: str) -> int:
    return {"missing": 0, "low": 1, "medium": 2, "high": 3}.get(confidence, 0)


def _answer_confidence(field, answer: str) -> str:
    if not answer:
        return "missing"
    if field.accepted_values and answer not in field.accepted_values:
        if any(answer.lower() == value.lower() for value in field.accepted_values):
            return "high"
        return "low"
    if field.expected_type in {"email", "date", "currency", "boolean"}:
        return "medium"
    return "high"
