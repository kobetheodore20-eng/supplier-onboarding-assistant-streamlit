from __future__ import annotations

import json
import os
from typing import Optional

from pydantic import ValidationError

from src.models.schemas import CanonicalSupplierData, DocumentExtraction


def maybe_extract_with_openai(extractions: list[DocumentExtraction]) -> Optional[CanonicalSupplierData]:
    """Optional enhancement path. Returns None when OpenAI is unavailable or invalid."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    joined = "\n\n".join(f"DOCUMENT: {doc.filename}\n{doc.text[:6000]}" for doc in extractions)
    schema = CanonicalSupplierData.model_json_schema()
    prompt = (
        "Extract a canonical supplier onboarding data model from the supplied documents. "
        "Use only supplied document evidence. Return strict JSON matching this schema:\n"
        f"{json.dumps(schema)}\n\n{joined}"
    )
    try:
        client = OpenAI()
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            messages=[
                {"role": "system", "content": "You extract structured supplier onboarding data. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return CanonicalSupplierData.model_validate_json(content)
    except (Exception, ValidationError):
        return None
