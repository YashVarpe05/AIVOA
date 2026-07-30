from __future__ import annotations

from app.ai.extraction import ExtractionEngine, deterministic_patch
from app.config import Settings
from app.schemas import ComplaintData, ComplaintPatch
from pytest import MonkeyPatch

FORMATTED_API_REPORT = """\
 Reference
NSF-QC-2026-0712
 Date submitted
 29 July 2026
CUSTOMER
COMPLAINT CONTACT
Northstar Formulations Private Limited
Plot 18, Pharma SEZ, Hyderabad, Telangana
500032, India
Dr. Kavya Menon
Manager - Quality Assurance
quality.complaints@northstar.example
+91 40 5550 0188
PRODUCT AND BATCH IDENTIFICATION
Product / material
Metformin Hydrochloride API
Grade / specification
IP / BP
Batch / lot number
MFH260712A
Manufacturing date
12 July 2026
Retest date
11 July 2029
Pack details
25 kg in one sealed HDPE drum with inner LDPE liner
COMPLAINT DETAILS
Black particulate matter observed during dispensing
During dispensing on 28 July 2026, black particulate matter was observed.
The affected quantity is 25 kg in one drum. No material from this drum was used
in production and no patient exposure or adverse event was reported.
The drum has been placed on quality hold. A representative sample and photographs are available for investigation.
Storage was controlled at 20-25 C in a dry warehouse.
"""


def test_assignment_spelling_and_absent_facts_are_handled() -> None:
    patch = deterministic_patch(
        ("Apollo Pharmacy reported discolored capsules in amoxicylin capsules 500 mg."),
        ComplaintData(),
    )
    assert patch.customer_name == "Apollo Pharmacy"
    assert patch.product_name == "Amoxicillin Capsules"
    assert patch.product_strength == "500 mg"
    assert patch.complaint_category == "Discoloration / appearance"
    assert patch.batch_number is None
    assert patch.affected_quantity is None


def test_exact_video_prompt_extracts_batch_and_dates_without_delimiters() -> None:
    patch = deterministic_patch(
        (
            "Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules "
            "500 mg. Batch number AMX240602. Manufacturing date March 2026. "
            "Expiry date February 2028. Please log this complaint."
        ),
        ComplaintData(),
    )
    assert patch.customer_name == "Apollo Pharmacy"
    assert patch.product_name == "Amoxicillin Capsules"
    assert patch.product_strength == "500 mg"
    assert patch.batch_number == "AMX240602"
    assert patch.manufacturing_date == "2026-03"
    assert patch.expiry_date == "2028-02"


def test_provider_patch_ignores_non_patch_metadata() -> None:
    patch = ComplaintPatch.model_validate(
        {
            "batch_number": "AMX240602",
            "affected_quantity": 48,
            "status": None,
        }
    )
    assert patch.batch_number == "AMX240602"
    assert patch.affected_quantity == 48
    assert "status" not in patch.model_dump()


def test_provider_quantity_and_container_strings_stay_in_groq_mode(
    monkeypatch: MonkeyPatch,
) -> None:
    engine = ExtractionEngine(Settings(groq_api_key="test-key", force_demo_mode=False))

    def provider_shape(*args, **kwargs):
        return {
            "affected_quantity": "25 kg",
            "number_of_containers": "one HDP drum",
            "status": None,
        }

    monkeypatch.setattr(engine, "_extract_with_groq", provider_shape)
    outcome = engine.extract(
        "Metformin Hydrochloride API complaint received.",
        ComplaintData(product_name="Metformin Hydrochloride"),
    )
    assert outcome.mode == "groq"
    assert outcome.fallback_reason is None
    assert outcome.patch.affected_quantity == 25
    assert outcome.patch.quantity_unit == "kg"
    assert outcome.patch.number_of_containers == 1
    assert outcome.patch.packaging_type == "HDPE drum"


def test_label_aware_pdf_layout_avoids_headings_and_reference_numbers() -> None:
    patch = deterministic_patch(
        FORMATTED_API_REPORT,
        ComplaintData(),
        source_filename="metformin-api-customer-complaint.pdf",
        source_type="document",
    )
    assert patch.batch_number == "MFH260712A"
    assert patch.customer_phone == "+91 40 5550 0188"
    assert patch.received_date == "2026-07-29"
    assert patch.customer_name == "Northstar Formulations Private Limited"
    assert patch.contact_person == "Dr. Kavya Menon"
    assert patch.product_name == "Metformin Hydrochloride"
    assert patch.grade == "IP/BP"
    assert patch.number_of_containers == 1
    assert patch.packaging_type == "HDPE drum"
    assert patch.patient_exposure is False
    assert patch.adverse_event_reported is False
    assert patch.sample_available is True
    assert patch.photos_available is True
    assert patch.storage_conditions == "20-25 C in a dry warehouse"


def test_provider_failure_uses_deterministic_fallback(
    monkeypatch: MonkeyPatch,
) -> None:
    engine = ExtractionEngine(Settings(groq_api_key="test-key", force_demo_mode=False))

    def fail_provider(*args, **kwargs):
        raise TimeoutError("simulated provider timeout")

    monkeypatch.setattr(engine, "_extract_with_groq", fail_provider)
    outcome = engine.extract(
        "Batch number is FALL2601 and affected quantity is 18 capsules.",
        ComplaintData(product_name="Amoxicillin Capsules"),
    )
    assert outcome.mode == "groq_fallback"
    assert outcome.fallback_reason
    assert outcome.patch.batch_number == "FALL2601"
    assert outcome.patch.affected_quantity == 18
