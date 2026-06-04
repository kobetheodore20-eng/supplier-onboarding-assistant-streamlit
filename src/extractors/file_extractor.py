from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import BinaryIO, Union

import pandas as pd

from src.models.schemas import DocumentExtraction, ExtractedItem


EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
VAT_RE = re.compile(r"\b[A-Z]{2}[A-Z0-9]{8,13}\b")
DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\b")
MONEY_RE = re.compile(r"(?:EUR|€|GBP|£|USD|\$)\s?[\d,.]+(?:\s?(?:million|m|k))?", re.I)


def extract_file(file: BinaryIO, filename: str) -> DocumentExtraction:
    suffix = Path(filename).suffix.lower()
    data = file.read()
    if suffix == ".csv":
        return _extract_csv(data, filename)
    if suffix == ".xlsx":
        return _extract_xlsx(data, filename)
    if suffix == ".pdf":
        return _extract_pdf(data, filename)
    if suffix == ".txt":
        text = data.decode("utf-8", errors="ignore")
        return _text_extraction(filename, "txt", text, "line 1")
    raise ValueError(f"Unsupported file type: {suffix}")


def extract_path(path: Union[str, Path]) -> DocumentExtraction:
    path = Path(path)
    with path.open("rb") as handle:
        return extract_file(handle, path.name)


def _extract_csv(data: bytes, filename: str) -> DocumentExtraction:
    df = pd.read_csv(io.BytesIO(data))
    items = _items_from_dataframe(df, filename, "CSV", "Sheet1")
    text = df.to_csv(index=False)
    return DocumentExtraction(filename=filename, file_type="csv", text=text, items=items, tables=[{"sheet": "Sheet1", "rows": df.to_dict("records")}])


def _extract_xlsx(data: bytes, filename: str) -> DocumentExtraction:
    try:
        workbook = pd.read_excel(io.BytesIO(data), sheet_name=None)
    except ImportError:
        workbook = _read_simple_xlsx(data)
    all_items: list[ExtractedItem] = []
    tables = []
    text_parts = []
    for sheet_name, df in workbook.items():
        all_items.extend(_items_from_dataframe(df, filename, "XLSX", sheet_name))
        tables.append({"sheet": sheet_name, "rows": df.fillna("").to_dict("records")})
        text_parts.append(f"[{sheet_name}]\n{df.to_csv(index=False)}")
    return DocumentExtraction(filename=filename, file_type="xlsx", text="\n".join(text_parts), items=all_items, tables=tables)


def _read_simple_xlsx(data: bytes) -> dict[str, pd.DataFrame]:
    namespace = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}
    workbook: dict[str, pd.DataFrame] = {}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        shared_strings = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for item in root.findall(".//main:si", namespace):
                shared_strings.append("".join(node.text or "" for node in item.findall(".//main:t", namespace)))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rel_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rels = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rel_root}
        for sheet in wb_root.findall(".//main:sheet", namespace):
            name = sheet.attrib["name"]
            rel_id = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = rels[rel_id]
            sheet_path = "xl/" + target.lstrip("/")
            sheet_root = ET.fromstring(zf.read(sheet_path))
            rows = []
            for row in sheet_root.findall(".//main:row", namespace):
                values = []
                for cell in row.findall("main:c", namespace):
                    cell_type = cell.attrib.get("t")
                    value_node = cell.find("main:v", namespace)
                    inline_node = cell.find("main:is/main:t", namespace)
                    raw = value_node.text if value_node is not None else inline_node.text if inline_node is not None else ""
                    if cell_type == "s" and raw:
                        raw = shared_strings[int(raw)]
                    values.append(raw or "")
                rows.append(values)
            if rows:
                header, *body = rows
                workbook[name] = pd.DataFrame(body, columns=header)
    return workbook


def _extract_pdf(data: bytes, filename: str) -> DocumentExtraction:
    try:
        from pypdf import PdfReader
    except ImportError:
        return DocumentExtraction(filename=filename, file_type="pdf", text="", items=[])

    reader = PdfReader(io.BytesIO(data))
    parts = []
    items: list[ExtractedItem] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        parts.append(f"[page {index}]\n{text}")
        text_doc = _text_extraction(filename, "pdf", text, f"page {index}")
        items.extend(text_doc.items)
    return DocumentExtraction(filename=filename, file_type="pdf", text="\n\n".join(parts), items=items)


def _items_from_dataframe(df: pd.DataFrame, filename: str, file_type: str, sheet_name: str) -> list[ExtractedItem]:
    items: list[ExtractedItem] = []
    clean_df = df.fillna("")
    for row_index, row in clean_df.iterrows():
        row_number = row_index + 2
        row_text = " | ".join(f"{col}: {row[col]}" for col in clean_df.columns if str(row[col]).strip())
        for col_index, column in enumerate(clean_df.columns, start=1):
            value = str(row[column]).strip()
            if not value:
                continue
            key = _normalize_key(str(column))
            cell = f"{sheet_name}!{_excel_col(col_index)}{row_number}"
            items.append(ExtractedItem(key=key, value=value, source_document=filename, source_location=cell, snippet=row_text, confidence="medium"))
    doc = _text_extraction(filename, file_type.lower(), clean_df.to_csv(index=False), f"sheet {sheet_name}")
    items.extend(doc.items)
    return items


def _text_extraction(filename: str, file_type: str, text: str, default_location: str) -> DocumentExtraction:
    items: list[ExtractedItem] = []
    labels = {
        "company_name": r"(?:Legal Company Name|Company Name|Supplier Name)\s*[:,-]\s*(.+)",
        "trading_name": r"(?:Trading Name)\s*[:,-]\s*(.+)",
        "registration_number": r"(?:Registration Number|Company Registration)\s*[:,-]\s*(.+)",
        "vat_number": r"(?:VAT Number|VAT)\s*[:,-]\s*([A-Z0-9]+)",
        "primary_contact_name": r"(?:Primary Contact|Contact Name)\s*[:,-]\s*(.+)",
        "primary_contact_email": r"(?:Email|Contact Email)\s*[:,-]\s*([\w.+%-]+@[\w.-]+\.\w+)",
        "primary_contact_phone": r"(?:Phone|Telephone)\s*[:,-]\s*(.+)",
        "street": r"(?:Street|Address)\s*[:,-]\s*(.+)",
        "city": r"(?:City)\s*[:,-]\s*(.+)",
        "postal_code": r"(?:Postal Code|Postcode|ZIP)\s*[:,-]\s*(.+)",
        "country": r"(?:Country)\s*[:,-]\s*(.+)",
        "factory_name": r"(?:Factory Name|Site Name)\s*[:,-]\s*(.+)",
        "factory_address": r"(?:Factory Address|Site Address)\s*[:,-]\s*(.+)",
        "country_of_origin": r"(?:Country of Origin)\s*[:,-]\s*(.+)",
        "product_name": r"(?:Product Name)\s*[:,-]\s*(.+)",
        "category": r"(?:Category|Product Category)\s*[:,-]\s*(.+)",
        "sku": r"(?:SKU|Item Code)\s*[:,-]\s*(.+)",
        "ingredients_or_materials": r"(?:Ingredients|Materials)\s*[:,-]\s*(.+)",
        "brcgs_valid_until": r"(?:BRCGS valid until|BRCGS Certificate Expiry)\s*[:,-]\s*(.+)",
        "ifs_valid_until": r"(?:IFS valid until|IFS Certificate Expiry)\s*[:,-]\s*(.+)",
        "organic_valid_until": r"(?:Organic valid until|Organic Certificate Expiry)\s*[:,-]\s*(.+)",
        "packaging_material": r"(?:Packaging Material|Primary Packaging)\s*[:,-]\s*(.+)",
        "recyclable": r"(?:Recyclable)\s*[:,-]\s*(Yes|No|Partially)",
        "insurance_provider": r"(?:Insurance Provider|Insurer)\s*[:,-]\s*(.+)",
        "coverage_amount": r"(?:Coverage Amount|Limit of Indemnity|Insurance Amount)\s*[:,-]\s*(.+)",
        "insurance_expiry_date": r"(?:Policy Expiry|Insurance Expiry|Expiry Date)\s*[:,-]\s*(.+)",
        "sustainability_policy": r"(?:Sustainability Policy)\s*[:,-]\s*(Yes|No)",
        "carbon_reporting": r"(?:Carbon Reporting|Scope 1 and 2)\s*[:,-]\s*(Yes|No)",
        "no_child_labor": r"(?:No Child Labor|Child Labour|Child Labor)\s*[:,-]\s*(Yes|No)",
        "sanctions_compliance": r"(?:Sanctions Compliance)\s*[:,-]\s*(Yes|No)",
        "data_accuracy_owner": r"(?:Data Accuracy Owner|Responsible Person)\s*[:,-]\s*(.+)"
    }
    for key, pattern in labels.items():
        match = re.search(pattern, text, re.I)
        if match:
            value = match.group(1).strip().splitlines()[0]
            items.append(ExtractedItem(key=key, value=value, source_document=filename, source_location=default_location, snippet=_snippet(text, value), confidence="high"))
    for email in EMAIL_RE.findall(text):
        items.append(ExtractedItem(key="primary_contact_email", value=email, source_document=filename, source_location=default_location, snippet=_snippet(text, email), confidence="medium"))
    for vat in VAT_RE.findall(text):
        items.append(ExtractedItem(key="vat_number", value=vat, source_document=filename, source_location=default_location, snippet=_snippet(text, vat), confidence="medium"))
    for money in MONEY_RE.findall(text):
        items.append(ExtractedItem(key="coverage_amount", value=money, source_document=filename, source_location=default_location, snippet=_snippet(text, money), confidence="medium"))
    for date in DATE_RE.findall(text):
        lower = text.lower()
        key = "date"
        if "insurance" in lower or "policy" in lower:
            key = "insurance_expiry_date"
        if "brcgs" in lower:
            key = "brcgs_valid_until"
        if "ifs" in lower:
            key = "ifs_valid_until"
        if "organic" in lower:
            key = "organic_valid_until"
        items.append(ExtractedItem(key=key, value=date, source_document=filename, source_location=default_location, snippet=_snippet(text, date), confidence="medium"))
    return DocumentExtraction(filename=filename, file_type=file_type, text=text, items=items)


def _snippet(text: str, value: str) -> str:
    index = text.lower().find(value.lower())
    if index < 0:
        return text[:180]
    start = max(0, index - 70)
    end = min(len(text), index + len(value) + 70)
    return " ".join(text[start:end].split())


def _excel_col(index: int) -> str:
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _normalize_key(column: str) -> str:
    key = column.strip().lower().replace(" ", "_")
    aliases = {
        "legal_company_name": "company_name",
        "supplier_name": "company_name",
        "primary_contact": "primary_contact_name",
        "email": "primary_contact_email",
        "phone": "primary_contact_phone",
        "address": "street",
        "ingredients": "ingredients_or_materials",
        "materials": "ingredients_or_materials",
        "coverage": "coverage_amount",
    }
    return aliases.get(key, key)
