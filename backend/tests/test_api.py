from __future__ import annotations

from fastapi.testclient import TestClient

FDF_REPORT = (
    "On 29 July 2026, Cedarwell Pharmacy reported brown discoloration on "
    "12 Amoxicillin Capsules 500 mg, batch AMC260402, manufactured "
    "8 April 2026 and expiry March 2028. The blister seals were intact. "
    "No capsules were dispensed, no adverse event was reported, and photos "
    "plus a sample are available."
)


def test_health_reports_offline_mode(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "sqlite"
    assert payload["ai_mode"] == "demo"
    assert payload["model"] == "llama-3.3-70b-versatile"


def test_exact_video_prompt_runs_end_to_end(client: TestClient) -> None:
    response = client.post(
        "/api/copilot/chat",
        json={
            "message": (
                "Apollo Pharmacy reported discolored capsules in Amoxicillin "
                "Capsules 500 mg. Batch number AMX240602. Manufacturing date "
                "March 2026. Expiry date February 2028. Please log this complaint"
            )
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["complaint"]["customer_name"] == "Apollo Pharmacy"
    assert payload["complaint"]["complaint_source"] == "Pharmacy"
    assert payload["complaint"]["received_via"] == "Copilot"
    assert payload["complaint"]["batch_number"] == "AMX240602"
    assert payload["complaint"]["manufacturing_date"] == "2026-03"
    assert payload["complaint"]["expiry_date"] == "2028-02"
    assert payload["assessment"]["provisional_severity"] == "Major"
    assert payload["assessment"]["complaint_summary"]
    display_fields = {
        (
            "complaint_source"
            if change["field"] in {"complaint_source", "received_via"}
            else change["field"]
        )
        for change in payload["changes"]
    }
    assert f"I updated {len(display_fields)} field(s)" in payload["assistant_message"]
    assert "complaint source, received via" not in payload["assistant_message"]
    assert [step["node"] for step in payload["trace"]] == [
        "route_intent",
        "extract_fields",
        "risk_triage",
        "completeness_check",
        "duplicate_check",
        "investigation_support",
        "compose_response",
    ]


def test_log_edit_get_and_audit_flow(client: TestClient) -> None:
    logged = client.post("/api/copilot/chat", json={"message": FDF_REPORT})
    assert logged.status_code == 200, logged.text
    first = logged.json()
    session_id = first["session_id"]
    complaint = first["complaint"]

    assert complaint["customer_name"] == "Cedarwell Pharmacy"
    assert complaint["product_name"] == "Amoxicillin Capsules"
    assert complaint["product_strength"] == "500 mg"
    assert complaint["batch_number"] == "AMC260402"
    assert complaint["affected_quantity"] == 12
    assert complaint["quantity_unit"] == "capsules"
    assert complaint["patient_exposure"] is False
    assert complaint["adverse_event_reported"] is False
    assert complaint["sample_available"] is True
    assert complaint["photos_available"] is True
    assert first["assessment"]["provisional_severity"] == "Major"
    assert first["assessment"]["root_cause_recommendations"]
    assert first["assessment"]["capa_recommendations"]
    assert first["trace"][0]["node"] == "route_intent"
    assert any(step["node"] == "risk_triage" for step in first["trace"])
    assert first["mode"] == "demo"

    edited = client.post(
        "/api/copilot/chat",
        json={
            "session_id": session_id,
            "message": (
                "Sorry, the batch number is BMX24602 and the affected quantity "
                "is 48 capsules."
            ),
        },
    )
    assert edited.status_code == 200, edited.text
    second = edited.json()
    assert second["complaint"]["batch_number"] == "BMX24602"
    assert second["complaint"]["affected_quantity"] == 48
    assert second["complaint"]["product_name"] == "Amoxicillin Capsules"
    changed_fields = {change["field"] for change in second["changes"]}
    assert {"batch_number", "affected_quantity"} <= changed_fields

    state = client.get(f"/api/sessions/{session_id}")
    assert state.status_code == 200
    assert state.json()["complaint"] == second["complaint"]

    messages = client.get(f"/api/sessions/{session_id}/messages")
    assert messages.status_code == 200
    assert [item["role"] for item in messages.json()] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    audit = client.get(f"/api/sessions/{session_id}/audit")
    assert audit.status_code == 200
    events = audit.json()
    assert any(
        event["event_type"] == "field.updated"
        and event["field_name"] == "batch_number"
        and event["before_value"] == "AMC260402"
        and event["after_value"] == "BMX24602"
        for event in events
    )
    assert sum(event["event_type"] == "workflow.completed" for event in events) == 2


def test_exact_demo_fields_and_risk_are_recomputed_after_partial_edit(
    client: TestClient,
) -> None:
    report = """\
Complaint source: Market complaint
Originating site block: Hyderabad Plant / FDF Block 2
Impacted non-product materials (NPM): Printed carton and shipper label
Apollo Pharmacy reported discolored Amoxicillin Capsules 500 mg, batch AP260701.
Manufactured 2 July 2026 and expiry 1 July 2028.
Affected quantity is 24 capsules across 2 blister packs.
No capsules were dispensed and no adverse event was reported.
"""
    logged = client.post("/api/copilot/chat", json={"message": report})
    assert logged.status_code == 200, logged.text
    first = logged.json()
    complaint = first["complaint"]

    assert complaint["complaint_source"] == "Market complaint"
    assert complaint["customer_name"] == "Apollo Pharmacy"
    assert complaint["product_name"] == "Amoxicillin Capsules"
    assert complaint["product_strength"] == "500 mg"
    assert complaint["batch_number"] == "AP260701"
    assert complaint["affected_quantity"] == 24
    assert complaint["quantity_unit"] == "capsules"
    assert complaint["number_of_containers"] == 2
    assert complaint["packaging_type"] == "blister packs"
    assert complaint["manufacturing_date"] == "2026-07-02"
    assert complaint["expiry_date"] == "2028-07-01"
    assert complaint["originating_site_block"] == "Hyderabad Plant / FDF Block 2"
    assert (
        complaint["impacted_non_product_materials"]
        == "Printed carton and shipper label"
    )
    assert first["assessment"]["complaint_summary"]
    assert first["assessment"]["provisional_severity"] == "Major"

    edited = client.post(
        "/api/copilot/chat",
        json={
            "session_id": first["session_id"],
            "message": (
                "Actually, the patient was hospitalized after taking one capsule "
                "and this is an adverse event."
            ),
        },
    )
    assert edited.status_code == 200, edited.text
    second = edited.json()
    revised = second["complaint"]

    # A natural-language correction changes only stated facts.
    assert revised["patient_exposure"] is True
    assert revised["adverse_event_reported"] is True
    assert revised["medical_outcome"] == "Patient hospitalised"
    for preserved in (
        "complaint_source",
        "customer_name",
        "product_name",
        "product_strength",
        "batch_number",
        "affected_quantity",
        "quantity_unit",
        "number_of_containers",
        "packaging_type",
        "manufacturing_date",
        "expiry_date",
        "originating_site_block",
        "impacted_non_product_materials",
    ):
        assert revised[preserved] == complaint[preserved]

    # Risk and the structured complaint summary are regenerated after the edit.
    assert second["assessment"]["provisional_severity"] == "Critical"
    assert second["assessment"]["pv_referral"] == "yes"
    assert "exposure reported" in second["assessment"]["complaint_summary"].lower()
    changed_fields = {change["field"] for change in second["changes"]}
    assert changed_fields == {
        "patient_exposure",
        "adverse_event_reported",
        "medical_outcome",
    }


def test_save_list_and_duplicate_detection(client: TestClient) -> None:
    first = client.post("/api/copilot/chat", json={"message": FDF_REPORT}).json()
    save = client.post(f"/api/complaints/{first['session_id']}/save")
    assert save.status_code == 200, save.text
    saved = save.json()
    assert saved["complaint_number"].startswith("CMP-")
    assert saved["version"] == 1
    assert saved["status"] == "draft_for_qa_review"

    second_report = (
        "Cedarwell Pharmacy reported discolored Amoxicillin Capsules 500 mg "
        "from batch AMC260402. Affected quantity is 8 capsules and the sample "
        "is available."
    )
    second = client.post("/api/copilot/chat", json={"message": second_report})
    assert second.status_code == 200, second.text
    duplicates = second.json()["duplicates"]
    assert len(duplicates) == 1
    assert duplicates[0]["complaint_number"] == saved["complaint_number"]
    assert "Same batch/lot" in duplicates[0]["reasons"]

    listing = client.get("/api/complaints")
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert listing.json()[0]["severity"] == "Major"

    resave = client.post(f"/api/complaints/{first['session_id']}/save")
    assert resave.status_code == 200
    assert resave.json()["version"] == 2


def test_missing_session_is_404(client: TestClient) -> None:
    response = client.get("/api/sessions/not-a-real-session")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
