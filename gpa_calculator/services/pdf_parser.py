from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber

MODULE_CODE_RE = re.compile(r"^[A-Z]{2,}\d{3,}[A-Z0-9]*$")
VALID_GRADES = {"A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D", "I", "F", "P", "N"}

CANONICAL_COLUMNS = ["module_code", "module_title", "grade", "gpa_credit", "non_gpa_credit"]


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\n", " ").strip()


def _normalize_header(header: str) -> str:
    h = header.lower().strip()
    if "module" in h and ("code" in h or "no" in h):
        return "module_code"
    if "module" in h and ("title" in h or "name" in h):
        return "module_title"
    if "grade" in h:
        return "grade"
    if "gpa" in h and "credit" in h and "non" not in h:
        return "gpa_credit"
    if "non" in h and "gpa" in h and "credit" in h:
        return "non_gpa_credit"
    return ""


def _as_credit_token(token: str) -> str:
    token = token.strip()
    if token in {"", "-", "--"}:
        return "-"
    if re.match(r"^\d+(?:\.\d+)?$", token):
        return token
    return "-"


def _parse_line_record(line: str) -> dict[str, str] | None:
    text = " ".join(line.split())
    if not text or "sgpa" in text.lower():
        return None

    tokens = text.split(" ")
    if not tokens:
        return None

    code_idx = -1
    for i, token in enumerate(tokens):
        if MODULE_CODE_RE.match(token.upper()):
            code_idx = i
            break
    if code_idx == -1:
        return None

    # Try to locate a grade close to the end (most transcripts place it near credits).
    grade_idx = -1
    for i in range(len(tokens) - 1, code_idx, -1):
        t = tokens[i].upper()
        if t in VALID_GRADES:
            grade_idx = i
            break
    if grade_idx == -1:
        return None

    module_code = tokens[code_idx].upper()
    module_title = " ".join(tokens[code_idx + 1 : grade_idx]).strip()
    if not module_title:
        return None

    grade = tokens[grade_idx].upper()
    trailing = tokens[grade_idx + 1 :]

    # Heuristic: take next one/two tokens as credits (GPA then Non-GPA).
    gpa_credit = _as_credit_token(trailing[0]) if len(trailing) >= 1 else "-"
    non_gpa_credit = _as_credit_token(trailing[1]) if len(trailing) >= 2 else "-"

    return {
        "module_code": module_code,
        "module_title": module_title,
        "grade": grade,
        "gpa_credit": gpa_credit,
        "non_gpa_credit": non_gpa_credit,
    }


def _records_from_tables(pdf_path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables() or []
            for table in tables:
                if not table:
                    continue

                header = table[0]
                normalized = [_normalize_header(_clean_text(h)) for h in header]
                if not any(col in normalized for col in CANONICAL_COLUMNS):
                    continue

                col_idx: dict[str, int] = {}
                for idx, col_name in enumerate(normalized):
                    if col_name and col_name not in col_idx:
                        col_idx[col_name] = idx

                required = {"module_code", "module_title", "grade", "gpa_credit", "non_gpa_credit"}
                if not required.issubset(set(col_idx.keys())):
                    continue

                for row in table[1:]:
                    if not row:
                        continue
                    record = {
                        "module_code": _clean_text(row[col_idx["module_code"]]).upper(),
                        "module_title": _clean_text(row[col_idx["module_title"]]),
                        "grade": _clean_text(row[col_idx["grade"]]).upper(),
                        "gpa_credit": _clean_text(row[col_idx["gpa_credit"]]),
                        "non_gpa_credit": _clean_text(row[col_idx["non_gpa_credit"]]),
                    }
                    if record["module_code"] and record["module_title"]:
                        records.append(record)
    return records


def _records_from_camelot(pdf_path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    try:
        import camelot
    except Exception:
        return records

    try:
        tables = camelot.read_pdf(str(pdf_path), pages="all")
    except Exception:
        return records

    for table in tables:
        raw_df = table.df
        if raw_df.empty:
            continue
        header = [str(v) for v in raw_df.iloc[0].tolist()]
        normalized = [_normalize_header(_clean_text(h)) for h in header]

        col_idx: dict[str, int] = {}
        for idx, col_name in enumerate(normalized):
            if col_name and col_name not in col_idx:
                col_idx[col_name] = idx

        required = {"module_code", "module_title", "grade", "gpa_credit", "non_gpa_credit"}
        if not required.issubset(set(col_idx.keys())):
            continue

        for _, row in raw_df.iloc[1:].iterrows():
            record = {
                "module_code": _clean_text(row.iloc[col_idx["module_code"]]).upper(),
                "module_title": _clean_text(row.iloc[col_idx["module_title"]]),
                "grade": _clean_text(row.iloc[col_idx["grade"]]).upper(),
                "gpa_credit": _clean_text(row.iloc[col_idx["gpa_credit"]]),
                "non_gpa_credit": _clean_text(row.iloc[col_idx["non_gpa_credit"]]),
            }
            if record["module_code"] and record["module_title"]:
                records.append(record)
    return records


def _records_from_text(pdf_path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for line in text.splitlines():
                rec = _parse_line_record(line)
                if rec:
                    records.append(rec)
    return records


def _records_from_ocr(pdf_path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    try:
        import pytesseract
        from pdf2image import convert_from_path
    except Exception:
        return records

    try:
        images = convert_from_path(str(pdf_path), dpi=300)
    except Exception:
        return records

    for image in images:
        text = pytesseract.image_to_string(image)
        for line in text.splitlines():
            rec = _parse_line_record(line)
            if rec:
                records.append(rec)
    return records


def parse_results_pdf(pdf_path: str | Path) -> pd.DataFrame:
    """Extract module-level results from the academic PDF.

    Strategy order:
    1) Structured table extraction (pdfplumber)
    2) Raw text line parsing (pdfplumber)
    3) OCR fallback (pytesseract + pdf2image) when prior steps fail
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    records = _records_from_tables(path)
    if not records:
        records = _records_from_camelot(path)
    if not records:
        records = _records_from_text(path)
    if not records:
        records = _records_from_ocr(path)

    df = pd.DataFrame(records, columns=CANONICAL_COLUMNS)

    if df.empty:
        return df

    # Remove obvious non-data rows and malformed codes.
    df = df[df["module_code"].astype(str).str.match(MODULE_CODE_RE, na=False)]
    df = df[df["grade"].astype(str).str.upper().isin(VALID_GRADES)]

    return df.reset_index(drop=True)
