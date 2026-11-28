import re
from pathlib import Path

from docx import Document
from flask import Flask, render_template, request
from pypdf import PdfReader
from database import save_analysis

app = Flask(__name__)

# Starter keyword lists for the four roles in the capstone.
ROLE_SKILLS = {
    "Data Analyst": ["Python", "SQL", "Excel", "Power BI", "Tableau"],
    "Web Developer": ["HTML", "CSS", "JavaScript", "React", "Git"],
    "AI Engineer": ["Python", "Machine Learning", "PyTorch", "TensorFlow", "NLP"],
    "Cloud Engineer": ["Linux", "AWS", "Docker", "Kubernetes", "Terraform"],
}

SKILL_ALIASES = {
    "Power BI": ["PowerBI"],
    "Excel": ["MS Excel", "Microsoft Excel"],
    "JavaScript": ["JS"],
    "React": ["ReactJS"],
    "Machine Learning": ["ML"],
    "NLP": ["Natural Language Processing"],
    "AWS": ["Amazon Web Services"],
    "Kubernetes": ["K8s"],
}


def score_resume(text):
    checks = {
        "Email address": r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b",
        "Skills section": r"^[ \t]*(?:technical[ \t]+)?skills(?:[ \t]*:|[ \t]*$)",
        "Education section": r"^[ \t]*education(?:[ \t]*:|[ \t]*$)",
        "Projects section": r"^[ \t]*(?:(?:personal|academic|selected|technical)[ \t]+)?projects?[ \t]*(?:$|[:|–—-])",
        "Experience section": r"^[ \t]*(?:(?:work|professional)[ \t]+)?experience(?:[ \t]*:|[ \t]*$)",
    }

    missing = [
        label for label, pattern in checks.items()
        if not re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    ]
    return 20 * (len(checks) - len(missing)), missing


def match_role(text, role):
    # PDF extraction can split a phrase such as "Power BI" across lines.
    normalized = " ".join(text.split()).casefold()
    found = []
    missing = []

    for skill in ROLE_SKILLS[role]:
        names = [skill, *SKILL_ALIASES.get(skill, [])]
        detected = any(
            re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", normalized)
            for name in names
        )
        if detected:
            found.append(skill)
        else:
            missing.append(skill)

    return {
        "found": found,
        "missing": missing,
        "total": len(ROLE_SKILLS[role]),
    }


@app.route("/", methods=["GET", "POST"])
def home():
    role = request.form.get("role", "Data Analyst")
    context = {"roles": ROLE_SKILLS, "role": role}

    if request.method == "GET":
        return render_template("index.html", **context)

    if role not in ROLE_SKILLS:
        return render_template(
            "index.html", **context, error="Choose a role from the list."
        ), 400

    resume = request.files.get("resume")
    if not resume or not resume.filename:
        return render_template(
            "index.html", **context, error="Choose a resume file."
        ), 400

    extension = Path(resume.filename).suffix.lower()
    if extension not in {".pdf", ".docx"}:
        return render_template(
            "index.html", **context, error="Choose a PDF or DOCX file."
        ), 400

    try:
        if extension == ".pdf":
            reader = PdfReader(resume.stream)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            document = Document(resume.stream)
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    except Exception:
        return render_template(
            "index.html", **context, error="Could not read this file. Try another resume."
        ), 400

    if not text.strip():
        return render_template(
            "index.html", **context,
            error="No readable text found. Try a PDF with selectable text or a DOCX.",
        ), 422

    score, missing = score_resume(text)
    match = match_role(text, role)
    save_analysis(role, score, missing, match)

    return render_template(
        "index.html",
        **context,
        text=text,
        score=score,
        missing=missing,
        match=match,
    )
@app.get("/history")
def history():
    import json
    import sqlite3
    from contextlib import closing
    from database import DATABASE_PATH

    records = []
    if DATABASE_PATH.exists():
        with closing(sqlite3.connect(DATABASE_PATH)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute("""
                SELECT created_at, role, score, found_skills
                FROM analyses
                ORDER BY id DESC
                LIMIT 20
            """).fetchall()

        for row in rows:
            records.append({
                "created_at": row["created_at"],
                "role": row["role"],
                "score": row["score"],
                "skills": json.loads(row["found_skills"]),
            })

    return render_template("history.html", records=records)