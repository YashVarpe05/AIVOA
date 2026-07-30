from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

API_REPORT = """\
Complaint source: Customer email
Originating site block: Unit 3 / API Block
Impacted non-product materials (NPM): Inner LDPE liner
Customer: Northstar Formulations Ltd
Received: 29 July 2026
Metformin Hydrochloride API, IP/BP grade
Batch / Lot: MFH260712A
Manufactured: 12 July 2026
Retest date: 11 July 2029
Affected quantity: 25 kg in one sealed HDPE drum.
During dispensing, black particulate matter was observed in the powder.
The inner LDPE liner was intact, no material was used in production, and a
sample is available. No adverse event was reported.
"""

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SHIPPED_COMPLAINT_PDF = (
    PROJECT_ROOT / "output" / "pdf" / "metformin-api-customer-complaint.pdf"
)


def _text_pdf(text: str) -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    page = writer.pages[0]
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_reference = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_reference})}
    )
    stream = DecodedStreamObject()
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream.set_data(f"BT /F1 10 Tf 40 720 Td ({safe_text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(output)
    return output.getvalue()


def test_txt_upload_and_post_extraction_edit(client: TestClient) -> None:
    response = client.post(
        "/api/copilot/upload",
        files={"file": ("api-complaint.txt", API_REPORT.encode(), "text/plain")},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    complaint = payload["complaint"]
    assert complaint["source_filename"] == "api-complaint.txt"
    assert complaint["complaint_source"] == "Customer email"
    assert complaint["received_via"] == "Document upload"
    assert complaint["product_name"] == "Metformin Hydrochloride"
    assert complaint["product_type"] == "API"
    assert complaint["grade"] == "IP/BP"
    assert complaint["batch_number"] == "MFH260712A"
    assert complaint["affected_quantity"] == 25
    assert complaint["quantity_unit"] == "kg"
    assert complaint["number_of_containers"] == 1
    assert complaint["packaging_type"] == "HDPE drum"
    assert complaint["originating_site_block"] == "Unit 3 / API Block"
    assert complaint["impacted_non_product_materials"] == "Inner LDPE liner"
    assert payload["assessment"]["provisional_severity"] == "Critical"
    assert "laboratory" in payload["assessment"]["next_action"].lower()
    assert "batch records" in payload["assessment"]["next_action"].lower()
    assert payload["assessment"]["complaint_summary"]

    edited = client.post(
        "/api/copilot/chat",
        json={
            "session_id": payload["session_id"],
            "message": (
                "Correction: the batch is CHG260712A and affected quantity is "
                "50 kg 2 HDP drums."
            ),
        },
    )
    assert edited.status_code == 200, edited.text
    revised = edited.json()["complaint"]
    assert revised["batch_number"] == "CHG260712A"
    assert revised["affected_quantity"] == 50
    assert revised["number_of_containers"] == 2
    assert revised["packaging_type"] == "HDPE drums"
    assert revised["product_name"] == "Metformin Hydrochloride"
    assert revised["complaint_source"] == "Customer email"
    assert revised["originating_site_block"] == "Unit 3 / API Block"
    assert revised["impacted_non_product_materials"] == "Inner LDPE liner"

    audit = client.get(f"/api/sessions/{payload['session_id']}/audit").json()
    upload_event = next(
        event for event in audit if event["event_type"] == "source.uploaded"
    )
    assert upload_event["event_data"]["filename"] == "api-complaint.txt"
    assert len(upload_event["event_data"]["sha256"]) == 64


def test_eml_upload_extracts_body_and_channel(client: TestClient) -> None:
    eml = (
        b"From: quality@cedarwell.example\r\n"
        b"To: complaints@example.test\r\n"
        b"Date: Wed, 29 Jul 2026 10:30:00 +0530\r\n"
        b"Subject: Product quality complaint\r\n"
        b"MIME-Version: 1.0\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Cedarwell Pharmacy reported discolored Amoxicillin Capsules 500 mg, "
        b"batch EML26001. Affected quantity is 10 capsules. "
        b"No adverse event was reported and a sample is available.\r\n"
    )
    response = client.post(
        "/api/copilot/upload",
        files={"file": ("complaint.eml", eml, "message/rfc822")},
    )
    assert response.status_code == 200, response.text
    complaint = response.json()["complaint"]
    assert complaint["received_via"] == "Email upload"
    assert complaint["source_filename"] == "complaint.eml"
    assert complaint["batch_number"] == "EML26001"
    assert complaint["customer_email"] == "quality@cedarwell.example"


def test_pdf_upload_extracts_embedded_text(client: TestClient) -> None:
    report = (
        "Cedarwell Pharmacy reported discolored Amoxicillin Capsules 500 mg "
        "from batch PDF26001. Affected quantity is 6 capsules. "
        "No adverse event was reported and a sample is available."
    )
    response = client.post(
        "/api/copilot/upload",
        files={"file": ("complaint.pdf", _text_pdf(report), "application/pdf")},
    )
    assert response.status_code == 200, response.text
    complaint = response.json()["complaint"]
    assert complaint["source_filename"] == "complaint.pdf"
    assert complaint["product_name"] == "Amoxicillin Capsules"
    assert complaint["batch_number"] == "PDF26001"
    assert complaint["affected_quantity"] == 6
    assert complaint["sample_available"] is True


def test_shipped_pdf_and_post_upload_correction_are_regression_covered(
    client: TestClient,
) -> None:
    assert SHIPPED_COMPLAINT_PDF.is_file(), (
        "The documented demonstration PDF must ship with the repository."
    )
    response = client.post(
        "/api/copilot/upload",
        files={
            "file": (
                SHIPPED_COMPLAINT_PDF.name,
                SHIPPED_COMPLAINT_PDF.read_bytes(),
                "application/pdf",
            )
        },
    )
    assert response.status_code == 200, response.text
    first = response.json()
    complaint = first["complaint"]

    assert complaint["source_filename"] == SHIPPED_COMPLAINT_PDF.name
    assert complaint["complaint_source"] == "Customer email"
    assert complaint["received_via"] == "Document upload"
    assert complaint["received_date"] == "2026-07-29"
    assert complaint["product_name"] == "Metformin Hydrochloride"
    assert complaint["product_type"] == "API"
    assert complaint["grade"] == "IP/BP"
    assert complaint["batch_number"] == "MFH260712A"
    assert complaint["manufacturing_date"] == "2026-07-12"
    assert complaint["retest_date"] == "2029-07-11"
    assert complaint["affected_quantity"] == 25
    assert complaint["quantity_unit"] == "kg"
    assert complaint["number_of_containers"] == 1
    assert complaint["packaging_type"] == "HDPE drum"
    assert (
        complaint["originating_site_block"]
        == "Northstar Hyderabad / API Dispensing Block"
    )
    assert complaint["impacted_non_product_materials"] == "None reported"
    description = complaint["complaint_description"]
    assert len(description) < 500
    assert "Northstar Formulations Private Limited" in description
    assert "black particulate matter" in description.lower()
    assert "25 kg across 1 HDPE drum" in description
    assert "inner LDPE liner and outer HDPE drum appeared intact" in description
    assert "placed on quality hold" in description
    assert "PRODUCT AND BATCH IDENTIFICATION" not in description
    assert "quality.complaints@northstar.example" not in description
    assert first["assessment"]["provisional_severity"] == "Critical"
    assert "laboratory" in first["assessment"]["next_action"].lower()
    assert "batch records" in first["assessment"]["next_action"].lower()
    assert first["assessment"]["qa_review_required"] is True
    assert "not a regulatory" in first["assessment"]["disclaimer"].lower()
    assert first["assessment"]["complaint_summary"]

    correction = client.post(
        "/api/copilot/chat",
        json={
            "session_id": first["session_id"],
            "message": (
                "Sorry, the batch number is CHG260712A and affected quantity "
                "is 50 kg 2 HDPE drums."
            ),
        },
    )
    assert correction.status_code == 200, correction.text
    revised = correction.json()["complaint"]

    assert revised["batch_number"] == "CHG260712A"
    assert revised["affected_quantity"] == 50
    assert revised["quantity_unit"] == "kg"
    assert revised["number_of_containers"] == 2
    assert revised["packaging_type"] == "HDPE drums"
    for preserved in (
        "source_filename",
        "complaint_source",
        "received_via",
        "received_date",
        "product_name",
        "product_type",
        "grade",
        "manufacturing_date",
        "retest_date",
        "originating_site_block",
        "impacted_non_product_materials",
        "complaint_description",
    ):
        assert revised[preserved] == complaint[preserved]


def test_rejects_unsupported_and_empty_uploads(client: TestClient) -> None:
    unsupported = client.post(
        "/api/copilot/upload",
        files={"file": ("complaint.docx", b"not a docx", "application/octet-stream")},
    )
    assert unsupported.status_code == 422
    assert "Unsupported file type" in unsupported.json()["detail"]

    empty = client.post(
        "/api/copilot/upload",
        files={"file": ("complaint.txt", b"", "text/plain")},
    )
    assert empty.status_code == 422
    assert "empty" in empty.json()["detail"].lower()
