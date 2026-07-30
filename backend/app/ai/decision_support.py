from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from app.schemas import (
    CapaRecommendation,
    ComplaintData,
    ComplaintPatch,
    CompletenessResult,
    DuplicateCandidate,
    FieldChange,
    ProductType,
    RiskAssessment,
    RootCauseRecommendation,
    Severity,
)


def apply_patch(
    current: ComplaintData, patch: ComplaintPatch
) -> tuple[ComplaintData, list[FieldChange]]:
    updated_data = current.model_dump(mode="json")
    changes: list[FieldChange] = []
    for field, after in patch.model_dump(mode="json", exclude_none=True).items():
        before = updated_data.get(field)
        if before == after:
            continue
        updated_data[field] = after
        changes.append(FieldChange(field=field, before=before, after=after))
    return ComplaintData.model_validate(updated_data), changes


def _combined_text(complaint: ComplaintData) -> str:
    values = (
        complaint.complaint_category,
        complaint.complaint_description,
        complaint.medical_outcome,
        complaint.initial_action,
        complaint.dosage_form,
        complaint.packaging_type,
    )
    return " ".join(value for value in values if value).lower()


def summarise_complaint(complaint: ComplaintData) -> str:
    """Create a source-faithful, compact summary without adding new facts."""

    product_parts = [
        complaint.product_name,
        complaint.product_strength or complaint.grade,
    ]
    product = " ".join(part for part in product_parts if part)
    subject = product or "the reported product"
    if complaint.batch_number:
        subject += f", batch {complaint.batch_number}"

    reporter = complaint.customer_name or "The complainant"
    if complaint.complaint_category:
        summary = (
            f"{reporter} reported {complaint.complaint_category.lower()} "
            f"involving {subject}."
        )
    elif complaint.complaint_description:
        description = re.split(r"(?<=[.!?])\s+", complaint.complaint_description)[0]
        description = description[:180].strip()
        summary = (
            f"{reporter} submitted a complaint involving {subject}: {description}"
        )
        if not summary.endswith((".", "!", "?")):
            summary += "."
    else:
        summary = f"{reporter} submitted a complaint involving {subject}."

    details: list[str] = []
    if complaint.affected_quantity is not None:
        details.append(
            f"Affected quantity: {complaint.affected_quantity:g} "
            f"{complaint.quantity_unit or 'units'}"
        )
    if complaint.number_of_containers is not None:
        container_detail = (
            f"{complaint.number_of_containers} container"
            f"{'' if complaint.number_of_containers == 1 else 's'}"
        )
        if complaint.packaging_type:
            container_detail += f" ({complaint.packaging_type})"
        details.append(container_detail)
    if complaint.patient_exposure is False:
        details.append("no exposure reported")
    elif complaint.patient_exposure is True:
        details.append("exposure reported")
    if complaint.adverse_event_reported is False:
        details.append("no adverse event reported")
    elif complaint.adverse_event_reported is True:
        details.append("adverse event reported")
    if details:
        detail_text = "; ".join(details)
        summary += " " + detail_text[:1].upper() + detail_text[1:] + "."
    return summary


def assess_risk(complaint: ComplaintData) -> RiskAssessment:
    text = _combined_text(complaint)
    critical_signals: list[str] = []
    major_signals: list[str] = []
    foreign_matter_signal = any(
        term in text
        for term in (
            "particulate",
            "foreign matter",
            "black particle",
            "contaminat",
        )
    )
    primary_container_signal = any(
        term in text
        for term in ("sealed", "liner", "primary container", "drum", "container")
    )
    api_foreign_matter_in_primary_container = (
        complaint.product_type == ProductType.API
        and foreign_matter_signal
        and primary_container_signal
    )

    if any(
        term in text
        for term in ("death", "life-threatening", "hospitalised", "hospitalized")
    ):
        critical_signals.append("A serious patient outcome is reported.")
    if any(
        term in text for term in ("wrong product", "wrong strength", "product mix-up")
    ):
        critical_signals.append(
            "A product identity or strength mix-up may expose patients."
        )
    if complaint.dosage_form == "Injection" and any(
        term in text
        for term in ("microbial", "particulate", "foreign matter", "contaminat")
    ):
        critical_signals.append(
            "A possible contamination defect involves an injectable product."
        )
    if any(term in text for term in ("glass particle", "metal particle")):
        critical_signals.append("A hazardous foreign particle is reported.")
    if api_foreign_matter_in_primary_container:
        critical_signals.append(
            "Visible foreign matter is reported in an API primary container, "
            "creating a potentially serious downstream manufacturing quality risk."
        )

    if any(
        term in text
        for term in (
            "discolor",
            "particulate",
            "foreign matter",
            "contaminat",
            "low assay",
            "high assay",
            "potency",
            "out of specification",
            "caking",
            "moisture",
            "leak",
            "broken capsule",
            "broken tablet",
            "degradation",
        )
    ):
        major_signals.append(
            "The reported defect could indicate contamination, degradation, "
            "packaging failure, or loss of performance."
        )
    if complaint.adverse_event_reported is True:
        major_signals.append(
            "A possible adverse event requires pharmacovigilance screening."
        )

    if critical_signals:
        severity = Severity.CRITICAL
        confidence = "high" if len(critical_signals) > 1 else "medium"
        rationale = critical_signals + major_signals
    elif major_signals:
        severity = Severity.MAJOR
        confidence = "medium"
        rationale = major_signals
    elif complaint.complaint_category:
        severity = Severity.MINOR
        confidence = "low"
        rationale = [
            (
                "The available description does not currently indicate likely patient "
                "harm, but QA must confirm the product-quality impact."
            )
        ]
    else:
        severity = Severity.UNKNOWN
        confidence = "low"
        rationale = [
            "The complaint description is not detailed enough to classify risk."
        ]

    if complaint.affected_quantity is not None:
        quantity = (
            f"{complaint.affected_quantity:g} {complaint.quantity_unit or 'units'}"
        )
        extent = f"{quantity} are currently reported affected; wider lot extent is unconfirmed."
    else:
        extent = "Affected quantity and wider distribution extent are not yet known."

    visible_terms = (
        "appearance",
        "discolor",
        "particulate",
        "label",
        "leak",
        "broken",
        "caking",
    )
    if any(term in text for term in visible_terms):
        detectability = "The reported defect is visually detectable, but occurrence elsewhere may not be."
    elif any(term in text for term in ("assay", "potency", "oos")):
        detectability = (
            "The defect generally requires sampling or laboratory testing to detect."
        )
    else:
        detectability = "Detectability cannot be assessed from the current information."

    if complaint.patient_exposure is False:
        exposure = "No patient exposure is reported."
    elif complaint.patient_exposure is True:
        exposure = "Patient exposure is reported and needs medical/PV follow-up."
    else:
        exposure = (
            "Patient or downstream manufacturing exposure has not been confirmed."
        )

    uncertainty_items = []
    if not complaint.batch_number:
        uncertainty_items.append("batch/lot")
    if complaint.affected_quantity is None:
        uncertainty_items.append("affected quantity")
    if complaint.patient_exposure is None:
        uncertainty_items.append("exposure status")
    if complaint.sample_available is None:
        uncertainty_items.append("sample availability")
    uncertainty = (
        "Key uncertainty remains around " + ", ".join(uncertainty_items) + "."
        if uncertainty_items
        else "The primary intake fields are present; investigation evidence is still pending."
    )

    immediate_actions = [
        "Route the draft to QA for documented triage.",
        "Preserve the original report, photographs, and available complaint sample.",
    ]
    if severity in {Severity.CRITICAL, Severity.MAJOR}:
        immediate_actions.insert(
            0,
            "Place identifiable affected stock on hold and assess distributed inventory.",
        )
        immediate_actions.append(
            "Review the batch, related batches, retention samples, deviations, and complaint history."
        )
    if foreign_matter_signal:
        immediate_actions.append(
            "Perform laboratory identification of the reported particles and compare the complaint and retention samples."
        )
    if complaint.adverse_event_reported is True or complaint.patient_exposure is True:
        immediate_actions.append(
            "Refer the safety information to Pharmacovigilance/Medical Safety."
        )

    if severity == Severity.CRITICAL:
        next_action = (
            "Urgent QA triage; quarantine affected material, initiate laboratory "
            "particle identification, and review manufacturing and batch records."
            if api_foreign_matter_in_primary_container
            else "Urgent QA triage with authorised Regulatory Affairs and market-action review."
        )
    elif severity == Severity.MAJOR:
        next_action = "Route to QA investigation; contain affected stock and determine batch/distribution extent."
    elif severity == Severity.MINOR:
        next_action = "QA triage and documented product-quality impact assessment."
    else:
        next_action = "Obtain missing complaint details before assigning a final QA triage priority."

    return RiskAssessment(
        complaint_summary=summarise_complaint(complaint),
        provisional_severity=severity,
        confidence=confidence,
        patient_harm=(
            "Potential for serious harm requires urgent assessment."
            if severity == Severity.CRITICAL
            else "Potential quality impact may cause therapeutic failure or reversible harm."
            if severity == Severity.MAJOR
            else "No meaningful patient harm is evident from current information."
            if severity == Severity.MINOR
            else "Patient impact is undetermined."
        ),
        likelihood_or_extent=extent,
        detectability=detectability,
        exposure_status=exposure,
        uncertainty=uncertainty,
        rationale=rationale,
        next_action=next_action,
        immediate_actions=immediate_actions,
        pv_referral=(
            "yes"
            if complaint.adverse_event_reported is True
            or complaint.patient_exposure is True
            else "no"
            if complaint.adverse_event_reported is False
            and complaint.patient_exposure is False
            else "needs review"
        ),
        regulatory_review=(
            "needs RA review"
            if severity == Severity.CRITICAL or complaint.adverse_event_reported is True
            else "not indicated yet"
        ),
        recall_assessment=(
            "needs authorised human review"
            if severity == Severity.CRITICAL
            else "not indicated yet"
        ),
    )


_FIELD_LABELS = {
    "complaint_source": "complaint source/channel",
    "received_date": "received date",
    "customer_name": "customer/complainant",
    "contact": "customer contact email or phone",
    "product_name": "product name",
    "product_detail": "product strength or API grade",
    "batch_number": "batch/lot number",
    "complaint_description": "complaint description",
    "complaint_category": "complaint category",
    "affected_quantity": "affected quantity and unit",
    "patient_exposure": "patient/downstream exposure status",
    "adverse_event_reported": "adverse-event status",
    "sample_available": "complaint sample availability",
    "storage_conditions": "storage/transport conditions",
}


def check_completeness(complaint: ComplaintData) -> CompletenessResult:
    present: dict[str, bool] = {
        "complaint_source": bool(complaint.complaint_source or complaint.received_via),
        "received_date": bool(complaint.received_date),
        "customer_name": bool(complaint.customer_name),
        "contact": bool(complaint.customer_email or complaint.customer_phone),
        "product_name": bool(complaint.product_name),
        "product_detail": bool(complaint.product_strength or complaint.grade),
        "batch_number": bool(complaint.batch_number),
        "complaint_description": bool(complaint.complaint_description),
        "complaint_category": bool(complaint.complaint_category),
        "affected_quantity": (
            complaint.affected_quantity is not None and bool(complaint.quantity_unit)
        ),
        "patient_exposure": complaint.patient_exposure is not None,
        "adverse_event_reported": complaint.adverse_event_reported is not None,
        "sample_available": complaint.sample_available is not None,
        "storage_conditions": bool(complaint.storage_conditions),
    }
    required = [
        "received_date",
        "customer_name",
        "product_name",
        "batch_number",
        "complaint_description",
        "complaint_category",
    ]
    recommended = [field for field in present if field not in required]
    weights = {field: 2 if field in required else 1 for field in present}
    total = sum(weights.values())
    achieved = sum(weight for field, weight in weights.items() if present[field])
    score = round(100 * achieved / total)

    missing_required = [
        _FIELD_LABELS[field] for field in required if not present[field]
    ]
    missing_recommended = [
        _FIELD_LABELS[field] for field in recommended if not present[field]
    ]
    if len(missing_required) >= 4:
        status = "insufficient"
    elif missing_required:
        status = "needs_information"
    else:
        status = "ready_for_qa_triage"

    question_map = {
        "complaint_source": "How was the complaint received?",
        "received_date": "When was the complaint received?",
        "customer_name": "Who reported the complaint?",
        "contact": "What is the reporter's email or phone number?",
        "product_name": "What is the exact product name?",
        "product_detail": "What is the product strength or API grade?",
        "batch_number": "What is the batch or lot number?",
        "complaint_description": "What exactly was observed?",
        "complaint_category": "How should the reported defect be categorised?",
        "affected_quantity": "How much product is affected, including the unit?",
        "patient_exposure": "Was any product used, dispensed, or consumed?",
        "adverse_event_reported": "Was any illness, injury, or adverse event reported?",
        "sample_available": "Is a complaint sample available for investigation?",
        "storage_conditions": "How was the product stored and transported?",
    }
    missing_keys = [field for field in required + recommended if not present[field]]
    questions = [question_map[field] for field in missing_keys[:5]]
    return CompletenessResult(
        score=score,
        status=status,
        present_fields=[
            _FIELD_LABELS[field] for field, value in present.items() if value
        ],
        missing_required=missing_required,
        missing_recommended=missing_recommended,
        follow_up_questions=questions,
    )


def _normalise(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def find_duplicates(
    complaint: ComplaintData,
    saved_complaints: list[dict[str, Any]],
) -> list[DuplicateCandidate]:
    candidates: list[DuplicateCandidate] = []
    current_product = _normalise(complaint.product_name)
    current_batch = _normalise(complaint.batch_number)
    current_category = _normalise(complaint.complaint_category)
    current_description = _normalise(complaint.complaint_description)
    if not any((current_product, current_batch, current_description)):
        return candidates

    for saved in saved_complaints:
        other = saved.get("complaint") or {}
        score = 0.0
        reasons: list[str] = []
        other_product = _normalise(other.get("product_name"))
        other_batch = _normalise(other.get("batch_number"))
        other_category = _normalise(other.get("complaint_category"))
        other_description = _normalise(other.get("complaint_description"))

        if current_batch and current_batch == other_batch:
            score += 0.45
            reasons.append("Same batch/lot")
        if current_product and current_product == other_product:
            score += 0.25
            reasons.append("Same product")
        if current_category and current_category == other_category:
            score += 0.15
            reasons.append("Same complaint category")
        if current_description and other_description:
            description_similarity = SequenceMatcher(
                None, current_description, other_description
            ).ratio()
            score += 0.15 * description_similarity
            if description_similarity >= 0.65:
                reasons.append("Similar complaint narrative")

        score = min(round(score, 3), 1.0)
        if score < 0.55:
            continue
        candidates.append(
            DuplicateCandidate(
                complaint_id=saved["id"],
                complaint_number=saved["complaint_number"],
                similarity=score,
                reasons=reasons,
                product_name=other.get("product_name"),
                batch_number=other.get("batch_number"),
                complaint_category=other.get("complaint_category"),
                status=saved.get("status", "unknown"),
            )
        )
    return sorted(candidates, key=lambda candidate: candidate.similarity, reverse=True)[
        :5
    ]


def add_investigation_recommendations(
    complaint: ComplaintData, assessment: RiskAssessment
) -> RiskAssessment:
    category = (complaint.complaint_category or "").lower()
    description = (complaint.complaint_description or "").lower()
    combined = f"{category} {description}"

    if any(term in combined for term in ("discolor", "appearance", "colour", "color")):
        roots = [
            RootCauseRecommendation(
                hypothesis="Moisture, oxygen, light, or temperature exposure affected product stability.",
                evidence_to_check=[
                    "Complaint and retention sample appearance/testing",
                    "Stability trend and storage/transport records",
                    "Container-closure integrity and seal parameters",
                ],
                confidence="medium",
            ),
            RootCauseRecommendation(
                hypothesis="Raw-material or process variability changed the product appearance.",
                evidence_to_check=[
                    "Batch record and deviations",
                    "Raw-material lots and supplier data",
                    "In-process controls and release results",
                ],
            ),
        ]
    elif any(term in combined for term in ("particulate", "foreign matter", "speck")):
        roots = [
            RootCauseRecommendation(
                hypothesis="Foreign matter entered from equipment, environment, or packaging components.",
                evidence_to_check=[
                    "Particle identification/microscopy",
                    "Equipment inspection and maintenance history",
                    "Packaging liner and container examination",
                    "Retention and upstream material samples",
                ],
                confidence="medium",
            )
        ]
    elif any(term in combined for term in ("leak", "seal", "closure")):
        roots = [
            RootCauseRecommendation(
                hypothesis="Container-closure or sealing-process variation compromised package integrity.",
                evidence_to_check=[
                    "Seal/closure settings and in-process checks",
                    "Packaging component lot history",
                    "Transport damage and complaint sample inspection",
                ],
                confidence="medium",
            )
        ]
    elif any(term in combined for term in ("label", "packaging", "mix-up")):
        roots = [
            RootCauseRecommendation(
                hypothesis="Line-clearance, label issuance, reconciliation, or artwork control failed.",
                evidence_to_check=[
                    "Packaging batch record",
                    "Line-clearance evidence",
                    "Label issuance and reconciliation",
                    "Approved artwork/version history",
                ],
                confidence="medium",
            )
        ]
    elif any(term in combined for term in ("assay", "potency", "oos")):
        roots = [
            RootCauseRecommendation(
                hypothesis="Process variability, sampling, analytical, or stability factors affected assay.",
                evidence_to_check=[
                    "OOS investigation and raw analytical data",
                    "Blend/process controls and deviations",
                    "Retention sample and stability results",
                ],
                confidence="low",
            )
        ]
    else:
        roots = [
            RootCauseRecommendation(
                hypothesis="The available intake does not yet support a specific causal hypothesis.",
                evidence_to_check=[
                    "Complaint sample and photographs",
                    "Batch and release records",
                    "Related deviations and complaint trend",
                    "Storage and distribution history",
                ],
            )
        ]

    capas = [
        CapaRecommendation(
            action_type="correction",
            action="Contain identifiable affected stock and preserve complaint evidence.",
            owner_role="Quality Assurance",
            effectiveness_check="Inventory reconciliation and evidence chain verified.",
        ),
        CapaRecommendation(
            action_type="corrective",
            action="Complete a risk-proportionate investigation and address the supported causal factor.",
            owner_role="Investigation owner with QA approval",
            effectiveness_check="Investigation conclusion approved and affected scope reconciled.",
        ),
        CapaRecommendation(
            action_type="preventive",
            action="Trend similar complaints and verify that the selected control prevents recurrence.",
            owner_role="Quality Systems",
            effectiveness_check="No recurrence above the SOP threshold during the defined review period.",
        ),
    ]
    return assessment.model_copy(
        update={
            "root_cause_recommendations": roots,
            "capa_recommendations": capas,
        }
    )


def compose_assistant_message(
    complaint: ComplaintData,
    assessment: RiskAssessment,
    completeness: CompletenessResult,
    changes: list[FieldChange],
    duplicate_count: int,
    intent: str,
) -> str:
    parts: list[str] = []
    if changes:
        display_aliases = {
            "complaint_reference": "complaint_number",
            "received_via": "source_channel",
            "complaint_source": "source_channel",
            "contact_person": "contact_name",
            "customer_email": "contact_email",
            "customer_phone": "contact_phone",
            "market_country": "country",
            "product_strength": "strength",
            "grade": "pharmacopeial_grade",
            "complaint_category": "defect_category",
            "pack_size": "pack_details",
            "packaging_type": "pack_details",
        }
        display_fields: list[str] = []
        seen_display_fields: set[str] = set()
        for change in changes:
            display_field = display_aliases.get(change.field, change.field)
            if display_field in seen_display_fields:
                continue
            seen_display_fields.add(display_field)
            display_fields.append(display_field)
        changed_labels = ", ".join(
            field.replace("_", " ") for field in display_fields[:6]
        )
        suffix = (
            f" and {len(display_fields) - 6} more"
            if len(display_fields) > 6
            else ""
        )
        parts.append(
            f"I updated {len(display_fields)} field(s): {changed_labels}{suffix}."
        )
    elif intent == "review_complaint":
        parts.append(
            "I reviewed the current complaint without changing controlled fields."
        )
    else:
        parts.append("I could not identify new complaint facts to update.")

    parts.append(
        f"Provisional risk: {assessment.provisional_severity.value}. "
        f"{assessment.next_action}"
    )
    if completeness.missing_required:
        missing = ", ".join(completeness.missing_required[:3])
        parts.append(f"Still needed for a stronger QA hand-off: {missing}.")
    else:
        parts.append("The core intake fields are ready for QA triage.")
    if duplicate_count:
        parts.append(
            f"I found {duplicate_count} possible duplicate(s); QA should review before linking records."
        )
    if (
        complaint.batch_number
        and any(change.field == "batch_number" for change in changes)
        and (
            complaint.manufacturing_date
            or complaint.expiry_date
            or complaint.retest_date
        )
    ):
        parts.append(
            "Because the batch changed, reconcile its manufacturing/expiry or retest dates "
            "against approved batch master data."
        )
    parts.append("This is an AI recommendation for QA review.")
    return " ".join(parts)
