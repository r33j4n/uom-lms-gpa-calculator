from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd


@dataclass
class ScaleConversion:
    key: str
    label: str
    value: float
    scale: str
    note: str


# Local grade percentage bands from the provided university benchmark table.
LOCAL_GRADE_BANDS: dict[str, tuple[float, float]] = {
    "A+": (85.0, 100.0),
    "A": (75.0, 84.0),
    "A-": (70.0, 74.0),
    "B+": (65.0, 69.0),
    "B": (60.0, 64.0),
    "B-": (55.0, 59.0),
    "C+": (50.0, 54.0),
    "C": (45.0, 49.0),
    "C-": (40.0, 44.0),
    "D": (35.0, 39.0),
    "I": (0.0, 34.0),
    "F": (0.0, 34.0),
}

US_GRADE_POINTS = {
    "A+": 4.0,
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "C-": 1.7,
    "D": 1.0,
    "I": 0.0,
    "F": 0.0,
}


def _midpoint_percentage(local_grade: str) -> float:
    low, high = LOCAL_GRADE_BANDS.get(local_grade, (0.0, 34.0))
    return (low + high) / 2.0


def _weighted_average(df: pd.DataFrame, point_getter: Callable[[pd.Series], float]) -> float:
    if df.empty:
        return 0.0

    weighted_sum = 0.0
    credit_sum = 0.0

    for _, row in df.iterrows():
        credits = float(row["gpa_credit"])
        if credits <= 0:
            continue
        points = point_getter(row)
        weighted_sum += points * credits
        credit_sum += credits

    if credit_sum <= 0:
        return 0.0

    return round(weighted_sum / credit_sum, 2)


def _germany_bavarian(local_cgpa: float) -> float:
    """Bavarian formula (1.0 best, 4.0 pass, 5.0 fail).

    x = 1 + 3 * (Nmax - Nd) / (Nmax - Nmin)
    using local scale max=4.2, minimum passing point=1.0.
    """
    n_max = 4.2
    n_min = 1.0
    n_d = local_cgpa

    if n_d < n_min:
        return 5.0

    converted = 1.0 + 3.0 * (n_max - n_d) / (n_max - n_min)
    return round(max(1.0, min(5.0, converted)), 2)


def _australia_point_from_percentage(mark: float) -> float:
    # ANU 7-point GPA scale by mark bands.
    if mark >= 80.0:
        return 7.0
    if mark >= 70.0:
        return 6.0
    if mark >= 60.0:
        return 5.0
    if mark >= 50.0:
        return 4.0
    return 0.0


def _uk_point_from_percentage(mark: float) -> float:
    # University of Birmingham GPA equivalence scale (4.25 max).
    if mark >= 75.0:
        return 4.25
    if mark >= 71.0:
        return 4.0
    if mark >= 67.0:
        return 3.75
    if mark >= 64.0:
        return 3.5
    if mark >= 61.0:
        return 3.25
    if mark >= 57.0:
        return 3.0
    if mark >= 54.0:
        return 2.75
    if mark >= 50.0:
        return 2.5
    if mark >= 48.0:
        return 2.25
    if mark >= 43.0:
        return 2.0
    if mark >= 40.0:
        return 1.5
    if mark >= 38.0:
        return 1.0
    if mark >= 35.0:
        return 0.5
    return 0.0


def _canada_point_from_percentage(mark: float) -> float:
    # McGill-style 4.0 scale mark bands.
    if mark >= 85.0:
        return 4.0
    if mark >= 80.0:
        return 3.7
    if mark >= 75.0:
        return 3.3
    if mark >= 70.0:
        return 3.0
    if mark >= 65.0:
        return 2.7
    if mark >= 60.0:
        return 2.3
    if mark >= 55.0:
        return 2.0
    if mark >= 50.0:
        return 1.0
    return 0.0


def convert_scales(modules_df: pd.DataFrame, local_cgpa: float) -> list[ScaleConversion]:
    if modules_df.empty:
        return [
            ScaleConversion("germany", "Germany (Bavarian)", 0.0, "1.0-5.0", "No GPA modules"),
            ScaleConversion("australia", "Australia", 0.0, "0-7", "No GPA modules"),
            ScaleConversion("uk", "United Kingdom", 0.0, "0-4.25", "No GPA modules"),
            ScaleConversion("us", "United States", 0.0, "0-4.0", "No GPA modules"),
            ScaleConversion("canada", "Canada", 0.0, "0-4.0", "No GPA modules"),
        ]

    modules = modules_df.copy()

    australia = _weighted_average(modules, lambda row: _australia_point_from_percentage(_midpoint_percentage(str(row["grade"]))))
    uk = _weighted_average(modules, lambda row: _uk_point_from_percentage(_midpoint_percentage(str(row["grade"]))))
    us = _weighted_average(modules, lambda row: float(US_GRADE_POINTS.get(str(row["grade"]), 0.0)))
    canada = _weighted_average(modules, lambda row: _canada_point_from_percentage(_midpoint_percentage(str(row["grade"]))))

    return [
        ScaleConversion(
            key="germany",
            label="Germany (Bavarian)",
            value=_germany_bavarian(local_cgpa),
            scale="1.0-5.0",
            note="Lower is better; 1.0 best, 4.0 pass, 5.0 fail",
        ),
        ScaleConversion(
            key="australia",
            label="Australia",
            value=australia,
            scale="0-7",
            note="ANU 7-point GPA band method",
        ),
        ScaleConversion(
            key="uk",
            label="United Kingdom",
            value=uk,
            scale="0-4.25",
            note="University of Birmingham GPA equivalence bands",
        ),
        ScaleConversion(
            key="us",
            label="United States",
            value=us,
            scale="0-4.0",
            note="4.0 weighted GPA with +/- grade points",
        ),
        ScaleConversion(
            key="canada",
            label="Canada",
            value=canada,
            scale="0-4.0",
            note="4.0 mark-to-point bands (McGill model)",
        ),
    ]
