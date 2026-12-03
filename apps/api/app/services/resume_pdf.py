"""Pure-Python ATS-clean PDF and DOCX resume renderers powered by fpdf2 and python-docx."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fpdf import FPDF

_UNICODE_REPLACEMENTS = str.maketrans(
    {
        "\u2013": "-",
        "\u2014": "--",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2192": "->",
        "\u20b9": "INR ",
    }
)


def _pdf_safe_text(value: Any) -> str:
    raw = str(value or "").translate(_UNICODE_REPLACEMENTS)
    return raw.encode("latin-1", "replace").decode("latin-1")


def _extract_header_and_contacts(
    title: str, content: dict[str, Any]
) -> tuple[str, str, str]:
    raw_profile = content.get("profile")
    profile: dict[str, Any] = raw_profile if isinstance(raw_profile, dict) else {}
    full_name = str(
        profile.get("full_name") or content.get("full_name") or title or "Student Resume"
    )
    headline_parts = [
        str(part)
        for part in (
            profile.get("degree"),
            profile.get("branch_or_specialization") or profile.get("branch"),
            profile.get("college_name"),
            f"Batch {profile['graduation_year']}" if profile.get("graduation_year") else None,
            f"CGPA {profile['cgpa']}" if profile.get("cgpa") is not None else None,
        )
        if part
    ]
    contact_parts = [
        str(part)
        for part in (
            profile.get("email"),
            profile.get("phone"),
            profile.get("linkedin_url"),
            profile.get("github_url"),
            profile.get("portfolio_url"),
        )
        if part
    ]
    return full_name, " | ".join(headline_parts), " | ".join(contact_parts)


def _format_entry_line(item: Any) -> str:
    if isinstance(item, dict):
        return " - ".join(
            str(item[k])
            for k in (
                "title",
                "name",
                "role",
                "company",
                "institution",
                "degree",
                "field_of_study",
                "organization",
                "description",
                "summary",
                "text",
                "claim",
                "score",
            )
            if item.get(k)
        )
    return str(item or "")


_RESUME_SECTIONS: tuple[tuple[str, str], ...] = (
    ("education", "EDUCATION"),
    ("experience", "WORK & RESEARCH EXPERIENCE"),
    ("projects", "PROJECTS"),
    ("certifications", "CERTIFICATIONS"),
    ("coursework", "RELEVANT COURSEWORK"),
    ("achievements", "ACHIEVEMENTS"),
    ("tailored_bullets", "GROUNDED ROLE HIGHLIGHTS"),
)


def render_resume_pdf(title: str, content: dict[str, Any]) -> bytes:
    """Render structured resume content into valid ATS-readable PDF bytes."""
    from fpdf import FPDF

    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    full_name, headline, contacts = _extract_header_and_contacts(title, content)

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, _pdf_safe_text(full_name), new_x="LMARGIN", new_y="NEXT")

    if headline:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(70, 80, 95)
        pdf.cell(0, 6, _pdf_safe_text(headline), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)

    if contacts:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(55, 65, 81)
        pdf.multi_cell(0, 5, _pdf_safe_text(contacts))
        pdf.set_text_color(0, 0, 0)

    summary = content.get("tailored_summary") or content.get("summary")
    if isinstance(summary, str) and summary.strip():
        _add_section_header(pdf, "SUMMARY")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, _pdf_safe_text(summary.strip()))

    skills = content.get("normalized_skills") or content.get("skills") or []
    if isinstance(skills, list) and skills:
        _add_section_header(pdf, "TECHNICAL SKILLS")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, _pdf_safe_text(", ".join(str(s) for s in skills)))

    for section_key, label in _RESUME_SECTIONS:
        entries = content.get(section_key)
        if not isinstance(entries, list) or not entries:
            continue
        _add_section_header(pdf, label)
        pdf.set_font("Helvetica", "", 10)
        for item in entries:
            line = _format_entry_line(item).strip()
            if line:
                pdf.multi_cell(0, 5, _pdf_safe_text(f"* {line}"))

    raw_out = pdf.output()
    return bytes(raw_out)


def render_resume_docx(title: str, content: dict[str, Any]) -> bytes:
    """Render structured resume content into valid ATS-clean OOXML DOCX bytes."""
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    full_name, headline, contacts = _extract_header_and_contacts(title, content)

    name_p = doc.add_paragraph()
    name_run = name_p.add_run(full_name)
    name_run.bold = True
    name_run.font.size = Pt(18)

    if headline:
        h_p = doc.add_paragraph(headline)
        if h_p.runs:
            h_p.runs[0].font.size = Pt(10)

    if contacts:
        c_p = doc.add_paragraph(contacts)
        if c_p.runs:
            c_p.runs[0].font.size = Pt(9.5)

    summary = content.get("tailored_summary") or content.get("summary")
    if isinstance(summary, str) and summary.strip():
        doc.add_heading("SUMMARY", level=2)
        doc.add_paragraph(summary.strip())

    skills = content.get("normalized_skills") or content.get("skills") or []
    if isinstance(skills, list) and skills:
        doc.add_heading("TECHNICAL SKILLS", level=2)
        doc.add_paragraph(", ".join(str(s) for s in skills))

    for section_key, label in _RESUME_SECTIONS:
        entries = content.get(section_key)
        if not isinstance(entries, list) or not entries:
            continue
        doc.add_heading(label, level=2)
        for item in entries:
            line = _format_entry_line(item).strip()
            if line:
                doc.add_paragraph(line, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _add_section_header(pdf: FPDF, title: str) -> None:
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 76, 129)
    pdf.cell(0, 6, _pdf_safe_text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(200, 210, 225)
    y = pdf.get_y()
    pdf.line(10, y, 200, y)
    pdf.ln(2)
    pdf.set_text_color(0, 0, 0)
