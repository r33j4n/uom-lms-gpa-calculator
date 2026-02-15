from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

# Grade map fixed to the requested 4.2 scale.
GRADE_POINTS: dict[str, float] = {
    "A+": 4.2,
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "C-": 1.5,
    "D": 1.0,
    "I": 0.0,
    "F": 0.0,
}


@dataclass
class CalculationResult:
    modules: pd.DataFrame
    total_gpa_credits: float
    cgpa: float


def _normalize_grade(grade: Any) -> str:
    if pd.isna(grade):
        return ""
    return str(grade).strip().upper()


def _to_float(value: Any) -> float | None:
    if pd.isna(value):
        return None
    raw = str(value).strip()
    if raw in {"", "-", "--"}:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _validate_columns(df: pd.DataFrame) -> None:
    required = {"module_code", "module_title", "grade", "gpa_credit", "non_gpa_credit"}
    missing = required - set(df.columns)
    if missing:
        missing_str = ", ".join(sorted(missing))
        raise ValueError(f"Missing required columns: {missing_str}")


def calculate_cgpa(modules_df: pd.DataFrame) -> CalculationResult:
    """Calculate CGPA from extracted module rows following business rules.

    Rules implemented:
    1) Keep GPA modules only (numeric GPA credit)
    2) Map grade -> grade point (4.2 scale)
    3) For repeated module codes, keep highest grade-point attempt only
    4) Compute weighted CGPA out of 4.2
    """
    _validate_columns(modules_df)

    df = modules_df.copy()
    df["module_code"] = df["module_code"].astype(str).str.strip().str.upper()
    df["module_title"] = df["module_title"].astype(str).str.strip()
    df["grade"] = df["grade"].apply(_normalize_grade)
    df["gpa_credit"] = df["gpa_credit"].apply(_to_float)

    # Keep only valid GPA-bearing modules and known grades.
    df = df[df["gpa_credit"].notna()]
    df = df[df["grade"].isin(GRADE_POINTS.keys())]

    if df.empty:
        return CalculationResult(modules=df, total_gpa_credits=0.0, cgpa=0.0)

    df["grade_point"] = df["grade"].map(GRADE_POINTS)

    # Repeat handling: rank by best grade point, then latest row index as tie breaker.
    df["row_order"] = range(len(df))
    df = (
        df.sort_values(["module_code", "grade_point", "row_order"], ascending=[True, False, False])
        .drop_duplicates(subset=["module_code"], keep="first")
        .sort_values("module_code")
    )

    df["quality_points"] = df["grade_point"] * df["gpa_credit"]
    total_gpa_credits = float(df["gpa_credit"].sum())

    if total_gpa_credits <= 0:
        cgpa = 0.0
    else:
        cgpa = round(float(df["quality_points"].sum()) / total_gpa_credits, 2)

    display_columns = ["module_code", "module_title", "grade", "gpa_credit", "grade_point"]
    return CalculationResult(
        modules=df[display_columns].copy(),
        total_gpa_credits=round(total_gpa_credits, 2),
        cgpa=cgpa,
    )
