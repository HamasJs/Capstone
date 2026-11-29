from io import BytesIO

from app.schemas.reports import ReportRequest


def create_pdf_report(report: ReportRequest) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=22 * mm,
        rightMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=report.title,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="Source",
            parent=styles["BodyText"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#52615A"),
            spaceAfter=6,
        )
    )
    story = [Paragraph(report.title, styles["Title"]), Spacer(1, 8 * mm)]
    for block in report.content.split("\n\n"):
        cleaned = block.strip().replace("\n", "<br/>")
        if cleaned:
            story.extend([Paragraph(cleaned, styles["BodyText"]), Spacer(1, 4 * mm)])
    if report.sources:
        story.extend([PageBreak(), Paragraph("Sources", styles["Heading1"]), Spacer(1, 3 * mm)])
        for source in report.sources:
            suffix = f" - {source.url}" if source.url else ""
            story.append(Paragraph(f"[{source.label}] {source.title}{suffix}", styles["Source"]))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#6B756F"))
        canvas.setFont("Helvetica", 8)
        canvas.drawString(22 * mm, 12 * mm, "Enterprise AI Operations Platform")
        canvas.drawRightString(188 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
