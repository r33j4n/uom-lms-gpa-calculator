import pandas as pd

from services.scale_converter import convert_scales


def test_scale_conversions_return_all_requested_countries():
    modules = pd.DataFrame(
        [
            {"module_code": "CS1001", "module_title": "Programming", "grade": "A", "gpa_credit": 3.0, "grade_point": 4.0},
            {"module_code": "MA1001", "module_title": "Math", "grade": "B+", "gpa_credit": 2.0, "grade_point": 3.3},
            {"module_code": "PH1001", "module_title": "Physics", "grade": "C", "gpa_credit": 1.0, "grade_point": 2.0},
        ]
    )

    conversions = convert_scales(modules, local_cgpa=3.43)

    assert len(conversions) == 5
    keys = {c.key for c in conversions}
    assert keys == {"germany", "australia", "uk", "us", "canada"}


def test_germany_bavarian_is_inverse_direction_to_local_gpa():
    modules = pd.DataFrame(
        [{"module_code": "CS1001", "module_title": "Programming", "grade": "A+", "gpa_credit": 3.0, "grade_point": 4.2}]
    )

    low_local = next(c for c in convert_scales(modules, local_cgpa=1.5) if c.key == "germany").value
    high_local = next(c for c in convert_scales(modules, local_cgpa=4.0) if c.key == "germany").value

    assert high_local < low_local
    assert 1.0 <= high_local <= 5.0


def test_empty_modules_returns_zeroed_conversions():
    conversions = convert_scales(pd.DataFrame(), local_cgpa=0.0)
    assert all(c.value == 0.0 for c in conversions)
