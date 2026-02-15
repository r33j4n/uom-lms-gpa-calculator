# GPA Calculator (PDF -> CGPA / 4.2)

Flask web app that:
- Uploads an academic results PDF
- Extracts module table data
- Ignores SGPA and non-GPA modules
- Resolves repeated modules by keeping highest grade
- Calculates final CGPA out of 4.2
- Calculates international equivalents:
  - Germany (Bavarian method)
  - Australia
  - UK
  - US
  - Canada

## Project Structure

```
gpa_calculator/
├── app.py
├── requirements.txt
├── README.md
├── services/
│   ├── __init__.py
│   ├── pdf_parser.py
│   └── gpa_calculator.py
├── templates/
│   ├── index.html
│   └── results.html
├── static/
│   └── styles.css
└── tests/
    ├── test_gpa_calculator.py
    └── test_scale_converter.py
```

## Setup

1. Create virtual environment:

```bash
cd /Users/r33j4n/Documents/New\ project/gpa_calculator
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. (Optional for OCR fallback) Install system tools:
- `tesseract`
- `poppler` (for `pdf2image`)

macOS example:

```bash
brew install tesseract poppler
```

4. Run app:

```bash
python -m flask --app app run --debug
```

Open: <http://127.0.0.1:5000>

## Calculation Logic

1. Extract rows with fields: `module_code`, `module_title`, `grade`, `gpa_credit`, `non_gpa_credit`
2. Keep only rows where `gpa_credit` is numeric
3. Ignore SGPA and all non-GPA rows (`gpa_credit='-'`)
4. Map grades using 4.2 scale:
   - A+ 4.2, A 4.0, A- 3.7, B+ 3.3, B 3.0, B- 2.7, C+ 2.3, C 2.0, C- 1.5, D 1.0, I/F 0.0
5. Repeat logic:
   - Group by module code and keep highest grade point attempt
6. Compute:

```text
CGPA = sum(grade_point * gpa_credit) / sum(gpa_credit)
```

7. Round CGPA to 2 decimals

## International Conversion Logic

After CGPA modules are cleaned using the same repeat and GPA-credit rules, the app also computes:

1. Germany (Bavarian method)
   - Formula: `x = 1 + 3 * (Nmax - Nd) / (Nmax - Nmin)`
   - Applied with local scale max `4.2` and minimum pass `1.0`
   - Output scale: `1.0` (best) to `5.0` (fail)
2. Australia (7-point)
   - Weighted GPA using ANU mark bands: HD/D/CR/P/N -> `7/6/5/4/0`
3. UK (4.25-point)
   - Weighted conversion using University of Birmingham GPA equivalence bands
4. US (4.0-point)
   - Weighted GPA using US plus/minus grade-point values (A/A+ -> 4.0, A- -> 3.7, ..., F -> 0)
5. Canada (4.0-point)
   - Weighted conversion using McGill-style mark-to-point bands

Important:
- There is no single national GPA standard for all institutions in Australia, UK, US, or Canada.
- Implemented methods are explicit published institutional scales, shown in-app as “method note”.

## Test Logic (Sample)

The included tests verify:
- Repeat module highest-grade selection
- Non-GPA module exclusion
- Zero-credit divide-by-zero protection
- International conversion outputs and edge cases

Run tests:

```bash
pytest -q
```

## Notes

- The parser tries extraction in this order:
  1. `pdfplumber` table extraction
  2. `camelot` extraction (if installed)
  3. `pdfplumber` text line parsing
  4. OCR fallback (`pytesseract` + `pdf2image`)
- SGPA values are never used in CGPA computation.

## Methodology References

- Germany Bavarian formula: https://www.haw-landshut.de/en/studying-at-haw-landshut/international-office/incomings/conversion-of-foreign-grades
- Australia GPA bands (ANU): https://www.anu.edu.au/students/program-administration/assessments-exams/grading-scale
- UK GPA bands (University of Birmingham): https://intranet.birmingham.ac.uk/as/registry/student-records/staff/grades.aspx
- US grade points (University of Connecticut): https://catalog.uconn.edu/academic-regulations/grade-information/
- Canada grade conversion (McGill): https://www.mcgill.ca/gradapplicants/international/grades

## Optional Camelot Install

`camelot-py` can conflict with `pdfplumber`'s pinned `pdfminer.six` in some environments.
If you want Camelot enabled, install a compatible Camelot version after base requirements:

```bash
pip install "camelot-py<1.0"
```
