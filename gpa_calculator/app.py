from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from services.gpa_calculator import calculate_cgpa
from services.pdf_parser import parse_results_pdf
from services.scale_converter import convert_scales

app = Flask(__name__)
app.secret_key = "replace-this-in-production"
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB


@app.route("/", methods=["GET"])
def index() -> str:
    return render_template("index.html")


def _is_pdf(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() == "pdf"


@app.route("/calculate", methods=["POST"])
def calculate() -> str:
    uploaded = request.files.get("pdf_file")
    if uploaded is None or uploaded.filename == "":
        flash("Please select a PDF file.", "error")
        return redirect(url_for("index"))

    if not _is_pdf(uploaded.filename):
        flash("Only PDF uploads are supported.", "error")
        return redirect(url_for("index"))

    safe_name = secure_filename(uploaded.filename)
    suffix = Path(safe_name).suffix or ".pdf"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        temp_path = Path(tmp.name)
        uploaded.save(temp_path)

    try:
        extracted_df = parse_results_pdf(temp_path)
        result = calculate_cgpa(extracted_df)
    except Exception as exc:
        flash(f"Failed to process PDF: {exc}", "error")
        return redirect(url_for("index"))
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass

    modules = result.modules.to_dict(orient="records")
    conversions = convert_scales(result.modules, result.cgpa)

    if not modules:
        flash("No GPA modules found in this PDF.", "warning")

    return render_template(
        "results.html",
        modules=modules,
        total_gpa_credits=result.total_gpa_credits,
        cgpa=result.cgpa,
        conversions=conversions,
    )


if __name__ == "__main__":
    app.run(debug=True)
