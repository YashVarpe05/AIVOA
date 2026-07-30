from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "metformin-api-customer-complaint.pdf"


def build_pdf() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    blue = colors.HexColor("#273DD9")
    ink = colors.HexColor("#182038")
    muted = colors.HexColor("#59627A")
    line = colors.HexColor("#D9DEEA")
    wash = colors.HexColor("#F3F6FC")

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=ink,
        spaceAfter=4,
    )
    small = ParagraphStyle(
        "Small",
        parent=body,
        fontSize=7.5,
        leading=10,
        textColor=muted,
    )
    label = ParagraphStyle(
        "Label",
        parent=small,
        fontName="Helvetica-Bold",
        textColor=muted,
        leading=9,
    )
    title = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=ink,
        spaceAfter=2,
    )
    right = ParagraphStyle("Right", parent=small, alignment=TA_RIGHT)
    section = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=blue,
        spaceBefore=8,
        spaceAfter=6,
    )

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="Metformin Hydrochloride API Customer Complaint",
        author="Northstar Formulations Private Limited",
        subject="Quality complaint notification for AI extraction demo",
    )

    story = []
    header = Table(
        [
            [
                Paragraph(
                    "<b>NORTHSTAR</b><br/><font size='7'>FORMULATIONS PRIVATE LIMITED</font>",
                    ParagraphStyle(
                        "Brand",
                        parent=body,
                        fontName="Helvetica",
                        fontSize=13,
                        leading=11,
                        textColor=colors.white,
                    ),
                ),
                Paragraph(
                    "QUALITY OPERATIONS<br/>Hyderabad, India",
                    ParagraphStyle(
                        "HeaderRight",
                        parent=right,
                        textColor=colors.white,
                    ),
                ),
            ]
        ],
        colWidths=[105 * mm, 54 * mm],
        rowHeights=[18 * mm],
    )
    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), blue),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 9),
                ("RIGHTPADDING", (-1, 0), (-1, 0), 9),
            ]
        )
    )
    story.extend([header, Spacer(1, 9 * mm)])

    heading = Table(
        [
            [
                [
                    Paragraph("Customer quality complaint", title),
                    Paragraph("Material quality notification - API", small),
                ],
                [
                    Paragraph("<b>Reference</b><br/>NSF-QC-2026-0712", right),
                    Spacer(1, 3 * mm),
                    Paragraph("<b>Date submitted</b><br/>29 July 2026", right),
                ],
            ]
        ],
        colWidths=[103 * mm, 56 * mm],
    )
    heading.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.extend([heading, Spacer(1, 6 * mm)])

    customer_data = [
        [Paragraph("CUSTOMER", label), Paragraph("COMPLAINT CONTACT", label)],
        [
            Paragraph(
                "<b>Northstar Formulations Private Limited</b><br/>Plot 18, Pharma SEZ, Hyderabad, Telangana 500032, India",
                body,
            ),
            Paragraph(
                "<b>Dr. Kavya Menon</b><br/>Manager - Quality Assurance<br/>quality.complaints@northstar.example<br/>+91 40 5550 0188",
                body,
            ),
        ],
    ]
    customer = Table(customer_data, colWidths=[80 * mm, 79 * mm])
    customer.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), wash),
                ("BOX", (0, 0), (-1, -1), 0.5, line),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, line),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([customer, Spacer(1, 4 * mm)])

    story.append(Paragraph("PRODUCT AND BATCH IDENTIFICATION", section))
    product_rows = [
        ["Complaint source", "Customer email"],
        ["Product / material", "Metformin Hydrochloride API"],
        ["Grade / specification", "IP / BP"],
        ["Batch / lot number", "MFH260712A"],
        ["Manufacturing date", "12 July 2026"],
        ["Retest date", "11 July 2029"],
        ["Pack details", "25 kg in one sealed HDPE drum with inner LDPE liner"],
        ["Originating site / block", "Northstar Hyderabad / API Dispensing Block"],
        [
            "Impacted NPM",
            "None reported; inner LDPE liner and outer HDPE drum appeared intact",
        ],
    ]
    product = Table(
        [[Paragraph(f"<b>{key}</b>", small), Paragraph(value, body)] for key, value in product_rows],
        colWidths=[48 * mm, 111 * mm],
    )
    product.setStyle(
        TableStyle(
            [
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, wash]),
                ("BOX", (0, 0), (-1, -1), 0.5, line),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, line),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([product, Spacer(1, 4 * mm)])

    story.append(Paragraph("COMPLAINT DETAILS", section))
    complaint_box = Table(
        [
            [
                Paragraph(
                    "<b>Black particulate matter observed during dispensing</b><br/><br/>"
                    "During dispensing on 28 July 2026, the customer observed several black particles in the "
                    "white crystalline powder. The inner LDPE liner and outer HDPE drum appeared intact. "
                    "The affected quantity is 25 kg in one drum. No material from this drum was used in "
                    "production and no patient exposure or adverse event was reported.<br/><br/>"
                    "The drum has been placed on quality hold. A representative sample and photographs are "
                    "available for investigation. Storage was controlled at 20-25 C in a dry warehouse.",
                    body,
                )
            ]
        ],
        colWidths=[159 * mm],
    )
    complaint_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), wash),
                ("BOX", (0, 0), (-1, -1), 0.75, line),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.extend([complaint_box, Spacer(1, 4 * mm)])

    actions = KeepTogether(
        [
            Paragraph("INITIAL CONTAINMENT AND REQUEST", section),
            Table(
                [
                    [
                        Paragraph(
                            "<font color='#B86612'><b>Material status</b></font><br/>"
                            "Affected drum segregated and placed on quality hold.",
                            body,
                        ),
                        Paragraph(
                            "<b>Requested response</b><br/>"
                            "Please investigate the batch, review the retention sample and related complaint "
                            "history, and provide initial acknowledgement within two working days.",
                            body,
                        ),
                    ]
                ],
                colWidths=[62 * mm, 97 * mm],
                style=TableStyle(
                    [
                        ("BOX", (0, 0), (-1, -1), 0.75, line),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, line),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 8),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ]
                ),
            ),
        ]
    )
    story.extend([actions, Spacer(1, 2 * mm)])

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(line)
        canvas.line(18 * mm, 12 * mm, A4[0] - 18 * mm, 12 * mm)
        canvas.setFillColor(muted)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(18 * mm, 8 * mm, "Confidential quality communication - demonstration data")
        canvas.drawRightString(
            A4[0] - 18 * mm,
            8 * mm,
            f"Page {document.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(OUTPUT)


if __name__ == "__main__":
    build_pdf()
