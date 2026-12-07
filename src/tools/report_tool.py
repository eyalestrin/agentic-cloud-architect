from collections.abc import Mapping
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Flowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


_FONT_DIR = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("ReportVera", str(_FONT_DIR / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("ReportVera-Bold", str(_FONT_DIR / "VeraBd.ttf")))


def _paragraph(value: object, style: ParagraphStyle) -> Paragraph:
    text = escape(str(value)).replace("\n", "<br/>")
    return Paragraph(text or " ", style)


def _append_details(story: list[Flowable], label: str, value: object,
                    styles: Mapping[str, ParagraphStyle]) -> None:
    if isinstance(value, dict):
        if label:
            story.append(Paragraph(escape(label.replace("_", " ").title()), styles["DetailHeading"]))
        for key, child in value.items():
            _append_details(story, str(key), child, styles)
    elif isinstance(value, list):
        if label:
            story.append(Paragraph(escape(label.replace("_", " ").title()), styles["DetailHeading"]))
        if not value:
            story.append(_paragraph("None reported", styles["Body"]))
        for index, child in enumerate(value, start=1):
            if isinstance(child, (dict, list)):
                story.append(Paragraph(f"Item {index}", styles["Subheading"]))
                _append_details(story, "", child, styles)
            else:
                story.append(_paragraph(f"- {child}", styles["Body"]))
    else:
        title = f"{label.replace('_', ' ').title()}: " if label else ""
        rendered = "Not available" if value is None else value
        story.append(_paragraph(f"{title}{rendered}", styles["Body"]))


def _section(story: list[Flowable], title: str, styles: Mapping[str, ParagraphStyle]) -> None:
    story.extend([Spacer(1, 10), Paragraph(escape(title), styles["Section"]), Spacer(1, 4)])


def write_analysis_pdf(result: Mapping[str, Any], output_path: Path, diagram_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], fontName="ReportVera-Bold",
                              fontSize=20, leading=24, alignment=TA_CENTER, textColor=colors.HexColor("#15324b")))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="ReportVera-Bold",
                              fontSize=14, leading=18, textColor=colors.HexColor("#15324b"), spaceBefore=8))
    styles.add(ParagraphStyle(name="DetailHeading", parent=styles["Heading3"], fontName="ReportVera-Bold",
                              fontSize=10, leading=13, spaceBefore=5, spaceAfter=2))
    styles.add(ParagraphStyle(name="Subheading", parent=styles["Heading4"], fontName="ReportVera-Bold",
                              fontSize=9, leading=12, leftIndent=8, spaceBefore=3))
    styles.add(ParagraphStyle(name="Body", parent=styles["BodyText"], fontName="ReportVera",
                              fontSize=8.5, leading=12, wordWrap="LTR", splitLongWords=1))
    styles.add(ParagraphStyle(name="TableBody", parent=styles["BodyText"], fontName="ReportVera",
                              fontSize=7.5, leading=10, wordWrap="LTR", splitLongWords=1))

    def footer(canvas: Canvas, document: BaseDocTemplate) -> None:
        canvas.saveState()
        canvas.setFont("ReportVera", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(document.leftMargin, 0.45 * inch, "Cloud Architect analysis - review all assumptions and evidence")
        canvas.drawRightString(letter[0] - document.rightMargin, 0.45 * inch, f"Page {document.page}")
        canvas.restoreState()

    story = [Paragraph("Cloud Architecture Analysis", styles["ReportTitle"]), Spacer(1, 8)]
    story.append(_paragraph(f"Selected provider: {result.get('provider', 'Not available')}", styles["Body"]))
    story.append(_paragraph(f"Weighted scores: {result.get('totals', {})}", styles["Body"]))

    _section(story, "Requirements", styles)
    request = {key: value for key, value in result.get("requirements", {}).items() if key != "output_directory"}
    _append_details(story, "", request, styles)
    _append_details(story, "Clarifications", result.get("answers", {}), styles)

    evaluation = result.get("evaluation", {})
    _section(story, "Provider comparison", styles)
    matrix = evaluation.get("matrix", [])
    if matrix:
        table_data = [[_paragraph(title, styles["TableBody"]) for title in
                       ("Pillar", "Weight", "AWS", "Azure", "GCP", "Justification")]]
        for row in matrix:
            table_data.append([
                _paragraph(row.get("pillar", ""), styles["TableBody"]),
                _paragraph(row.get("weight", ""), styles["TableBody"]),
                _paragraph(row.get("aws", ""), styles["TableBody"]),
                _paragraph(row.get("azure", ""), styles["TableBody"]),
                _paragraph(row.get("gcp", ""), styles["TableBody"]),
                _paragraph(row.get("justification", ""), styles["TableBody"]),
            ])
        table = Table(table_data, colWidths=[1.05 * inch, 0.48 * inch, 0.4 * inch, 0.48 * inch,
                                             0.4 * inch, 3.65 * inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce8f1")),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#aab7c4")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
    for key in ("rationale", "tradeoffs", "assumptions", "sources", "framework_assessments"):
        _append_details(story, key, evaluation.get(key, [] if key in {"assumptions", "sources", "framework_assessments"} else ""), styles)
    _append_details(story, "Independent comparison review", result.get("comparison_review", {}), styles)

    _section(story, "Selected architecture", styles)
    design = result.get("design", {})
    for key in ("summary", "framework_assessment", "sources"):
        if key in design:
            _append_details(story, key, design[key], styles)
    _append_details(story, "Provider override reason", result.get("override_reason", ""), styles)
    _append_details(story, "Diagram warnings", result.get("diagram_warnings", []), styles)
    if diagram_path.is_file():
        story.extend([Spacer(1, 6), Image(str(diagram_path), width=6.5 * inch, height=8.5 * inch,
                                         kind="proportional"), Spacer(1, 6)])
    else:
        story.append(_paragraph("Architecture diagram file was not available when this report was generated.", styles["Body"]))
    components = design.get("components", [])
    if components:
        _section(story, "Architecture components", styles)
        _append_details(story, "", components, styles)
    _append_details(story, "Architecture connections", design.get("edges", []), styles)

    _section(story, "Pricing evidence", styles)
    _append_details(story, "Estimated costs", result.get("costs", []), styles)
    _section(story, "Independent architecture review", styles)
    _append_details(story, "", result.get("review", {}), styles)
    _section(story, "Evidence and limitations", styles)
    _append_details(story, "Reference status", result.get("reference_status", ""), styles)
    _append_details(story, "Provider evidence", result.get("provider_evidence", {}), styles)
    _append_details(story, "Initial comparison before challenge", result.get("initial_evaluation", {}), styles)
    _append_details(story, "Research model", result.get("research_model", ""), styles)
    _append_details(story, "Review model", result.get("review_model", ""), styles)

    document = SimpleDocTemplate(str(output_path), pagesize=letter, rightMargin=0.55 * inch,
                                 leftMargin=0.55 * inch, topMargin=0.55 * inch, bottomMargin=0.7 * inch,
                                 title="Cloud Architecture Analysis", author="Cloud Architect")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output_path
