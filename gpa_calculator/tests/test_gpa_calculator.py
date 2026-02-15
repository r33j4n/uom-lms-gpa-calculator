import pandas as pd

from services.gpa_calculator import calculate_cgpa


def test_repeat_modules_keep_highest_grade_only():
    data = [
        {"module_code": "DI1008", "module_title": "German", "grade": "F", "gpa_credit": "2", "non_gpa_credit": "-"},
        {"module_code": "DI1008", "module_title": "German", "grade": "C", "gpa_credit": "2", "non_gpa_credit": "-"},
        {"module_code": "CS1001", "module_title": "Programming", "grade": "A", "gpa_credit": "3", "non_gpa_credit": "-"},
    ]
    df = pd.DataFrame(data)

    result = calculate_cgpa(df)

    assert len(result.modules) == 2
    german = result.modules[result.modules["module_code"] == "DI1008"].iloc[0]
    assert german["grade"] == "C"
    assert result.total_gpa_credits == 5.0
    assert result.cgpa == 3.2


def test_non_gpa_modules_are_ignored():
    data = [
        {"module_code": "IS1010", "module_title": "English", "grade": "A", "gpa_credit": "-", "non_gpa_credit": "2"},
        {"module_code": "IS1030", "module_title": "Sri Lankan Studies", "grade": "B", "gpa_credit": "-", "non_gpa_credit": "2"},
        {"module_code": "CS1001", "module_title": "Programming", "grade": "B+", "gpa_credit": "3", "non_gpa_credit": "-"},
    ]
    df = pd.DataFrame(data)

    result = calculate_cgpa(df)

    assert len(result.modules) == 1
    assert result.modules.iloc[0]["module_code"] == "CS1001"
    assert result.cgpa == 3.3


def test_zero_credits_produces_zero_cgpa():
    data = [
        {"module_code": "IN3000", "module_title": "Training", "grade": "P", "gpa_credit": "-", "non_gpa_credit": "6"}
    ]
    df = pd.DataFrame(data)

    result = calculate_cgpa(df)

    assert result.total_gpa_credits == 0.0
    assert result.cgpa == 0.0
