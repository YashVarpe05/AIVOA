from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from dateutil import parser as date_parser

from app.config import Settings
from app.schemas import ComplaintData, ComplaintPatch, ProductType

_DRUG_NAMES: list[tuple[str, str]] = [
    ("metformin hydrochloride", "Metformin Hydrochloride"),
    ("amoxicillin", "Amoxicillin"),
    ("amoxicylin", "Amoxicillin"),
    ("amoxycillin", "Amoxicillin"),
    ("amoxycylin", "Amoxicillin"),
    ("paracetamol", "Paracetamol"),
    ("acetaminophen", "Acetaminophen"),
    ("azithromycin", "Azithromycin"),
    ("atorvastatin", "Atorvastatin"),
    ("omeprazole", "Omeprazole"),
    ("pantoprazole", "Pantoprazole"),
    ("ciprofloxacin", "Ciprofloxacin"),
    ("ibuprofen", "Ibuprofen"),
]

_DOSAGE_FORMS: dict[str, str] = {
    "capsules": "Capsule",
    "capsule": "Capsule",
    "tablets": "Tablet",
    "tablet": "Tablet",
    "injection": "Injection",
    "injectable": "Injection",
    "syrup": "Syrup",
    "suspension": "Suspension",
    "cream": "Cream",
    "ointment": "Ointment",
    "solution": "Solution",
}

_CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (
        "Discoloration / appearance",
        ("discolor", "brown spot", "colour change", "color change"),
    ),
    (
        "Foreign particulate matter",
        ("black speck", "particulate", "foreign matter", "particle"),
    ),
    ("Contamination", ("contaminat", "microbial", "mould", "mold")),
    (
        "Container closure / leakage",
        ("leak", "seal failure", "broken seal", "liner torn"),
    ),
    ("Damaged product", ("broken capsule", "broken tablet", "cracked", "damaged")),
    (
        "Labelling / packaging",
        ("wrong label", "label mix", "mislabel", "missing label", "packaging"),
    ),
    (
        "Potency / assay",
        ("low assay", "high assay", "potency", "out of specification", "oos"),
    ),
    ("Caking / moisture", ("caking", "clump", "moisture", "lump")),
    ("Odour", ("unusual odor", "unusual odour", "bad smell")),
]

_DATE_FRAGMENT = (
    r"(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
    r"\d{4}[/-]\d{1,2}[/-]\d{1,2}|"
    r"\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|"
    r"[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|"
    r"[A-Za-z]{3,9}\s+\d{4})"
)


def _match(pattern: str, text: str, flags: int = re.IGNORECASE) -> str | None:
    result = re.search(pattern, text, flags)
    return result.group(1).strip(" \t\r\n.,;") if result else None


def _value_after_line_label(text: str, label_pattern: str) -> str | None:
    """Return the next non-empty PDF/text line after an exact field label."""

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for index, line in enumerate(lines[:-1]):
        if re.fullmatch(label_pattern, line, re.IGNORECASE):
            return lines[index + 1].strip(" \t\r\n.,;")
    return None


def _labelled_value(
    text: str, label_pattern: str, *, max_length: int = 200
) -> str | None:
    """Extract a same-line or next-line value from common complaint forms."""

    same_line = _match(
        rf"(?:^|[.;]\s*)(?:{label_pattern})\s*(?:is|:|=|-)\s*"
        rf"([^;\n]{{1,{max_length}}}?)(?=[.;](?:\s|$)|$)",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    return same_line or _value_after_line_label(text, rf"(?:{label_pattern})")


def _normalise_date(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip(" \t\r\n.,;")
    month_year_only = bool(re.fullmatch(r"[A-Za-z]{3,9}\s+\d{4}", cleaned))
    try:
        parsed = date_parser.parse(cleaned, dayfirst=True, fuzzy=False)
    except (ValueError, OverflowError):
        return cleaned
    return parsed.strftime("%Y-%m" if month_year_only else "%Y-%m-%d")


def _first_named_product(text: str) -> tuple[str | None, str | None]:
    lowered = text.lower()
    for needle, canonical in _DRUG_NAMES:
        if needle in lowered:
            dosage = next(
                (
                    display
                    for word, display in _DOSAGE_FORMS.items()
                    if re.search(rf"\b{word}\b", lowered)
                ),
                None,
            )
            name = f"{canonical} {dosage}s" if dosage == "Capsule" else canonical
            if dosage == "Tablet":
                name = f"{canonical} Tablets"
            return name, dosage
    return None, next(
        (
            display
            for word, display in _DOSAGE_FORMS.items()
            if re.search(rf"\b{word}\b", lowered)
        ),
        None,
    )


def _category(text: str) -> str | None:
    lowered = text.lower()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return category
    return None


def _specific_defect_phrase(text: str, category: str) -> str:
    lowered = text.lower()
    specific_patterns = (
        r"\b(?:black|brown|white|metallic)\s+(?:particles?|particulate matter)\b",
        r"\b(?:brown|yellow|black|pink)\s+discoloration\b",
        r"\bforeign\s+(?:particles?|particulate matter)\b",
    )
    for pattern in specific_patterns:
        result = re.search(pattern, lowered)
        if result:
            return result.group(0)
    return category.lower()


def _concise_document_description(text: str, data: dict[str, Any]) -> str:
    """Synthesize a compact narrative solely from explicitly extracted facts."""

    category = str(data.get("complaint_category") or "product quality issue")
    defect = _specific_defect_phrase(text, category)
    reporter = str(data.get("customer_name") or "The complainant")
    product = str(data.get("product_name") or "the reported product")
    batch = data.get("batch_number")
    subject = f"{product}, batch {batch}" if batch else product
    discovery_context = (
        " during dispensing"
        if re.search(r"\bduring dispensing\b", text, re.IGNORECASE)
        else ""
    )
    parts = [
        f"{reporter} reported {defect}{discovery_context} involving {subject}."
    ]

    quantity = data.get("affected_quantity")
    if quantity is not None:
        quantity_text = f"{quantity:g} {data.get('quantity_unit') or 'units'}"
        containers = data.get("number_of_containers")
        packaging = data.get("packaging_type")
        if containers is not None:
            container_text = (
                f"{containers} {packaging}"
                if packaging
                else f"{containers} container{'' if containers == 1 else 's'}"
            )
            quantity_text += f" across {container_text}"
        parts.append(f"Affected quantity: {quantity_text}.")

    section_match = re.search(
        r"COMPLAINT\s+DETAILS\s*(.*?)(?:INITIAL\s+CONTAINMENT|$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    evidence_text = section_match.group(1) if section_match else text
    flattened = re.sub(r"\s+", " ", evidence_text).strip()
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", flattened)
        if sentence.strip()
    ]
    container_sentence = next(
        (
            sentence
            for sentence in sentences
            if len(sentence) <= 260
            and any(
                term in sentence.lower()
                for term in ("liner", "seal", "drum", "container closure")
            )
            and any(
                term in sentence.lower()
                for term in ("intact", "torn", "damaged", "leak", "broken")
            )
        ),
        None,
    )
    if container_sentence:
        parts.append(
            container_sentence
            if container_sentence.endswith((".", "!", "?"))
            else f"{container_sentence}."
        )

    if data.get("initial_action"):
        parts.append(f"Initial action: {data['initial_action']}.")
    return " ".join(parts)[:1000]


def _parse_number(value: str) -> float:
    return float(value.replace(",", ""))


def deterministic_patch(
    text: str,
    current: ComplaintData,
    source_filename: str | None = None,
    source_type: str = "chat",
) -> ComplaintPatch:
    lowered = text.lower()
    existing_has_facts = bool(
        current.product_name or current.batch_number or current.complaint_description
    )
    correction = existing_has_facts and any(
        marker in lowered
        for marker in (
            "correction",
            "correct ",
            "sorry",
            "update ",
            "change ",
            "actually",
            "instead",
        )
    )
    data: dict[str, Any] = {}

    complaint_reference = _labelled_value(
        text,
        r"(?:complaint\s+reference|complaint\s+(?:number|no\.?|#)|reference)",
        max_length=80,
    )
    if complaint_reference:
        data["complaint_reference"] = complaint_reference

    batch = _value_after_line_label(
        text,
        r"(?:batch\s*/\s*lot|lot\s*/\s*batch|batch|lot)"
        r"\s*(?:number|no\.?|#)",
    )
    if not batch:
        batch = _match(
            r"\b(?:batch\s*/\s*lot|lot\s*/\s*batch|batch|lot)"
            r"(?:\s*(?:number|no\.?|#))?"
            r"(?:\s*(?:is|:|=)\s*|\s+)"
            r"([A-Z0-9][A-Z0-9/-]{3,})",
            text,
        )
    if not batch:
        rejected_batch_words = {
            "DETAILS",
            "IDENTIFICATION",
            "INFORMATION",
            "NUMBER",
            "RECORD",
            "REVIEW",
        }
        for candidate in re.findall(
            r"\b(?:from\s+)?(?:batch|lot)\s+([A-Z0-9][A-Z0-9/-]{3,})",
            text,
            re.IGNORECASE,
        ):
            if candidate.upper() not in rejected_batch_words:
                batch = candidate
                break
    if batch:
        data["batch_number"] = batch.upper()

    product_name, dosage_form = _first_named_product(text)
    labelled_product = _match(
        r"^(?:product(?:\s+name)?|material(?:\s+name)?)\s*:\s*"
        r"([^,\n;]{2,100})$",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if labelled_product:
        product_name = labelled_product
    if product_name:
        data["product_name"] = product_name
    if dosage_form:
        data["dosage_form"] = dosage_form

    explicit_api = bool(
        re.search(r"\b(?:API|active pharmaceutical ingredient)\b", text, re.IGNORECASE)
    )
    if explicit_api:
        data["product_type"] = ProductType.API
    elif dosage_form:
        data["product_type"] = ProductType.FDF

    grade = _match(
        r"\b((?:IP|BP|USP|EP|Ph\.?\s*Eur\.?)(?:\s*/\s*(?:IP|BP|USP|EP))?)\s*(?:grade)?\b",
        text,
    )
    if grade:
        data["grade"] = grade.upper().replace(" ", "")

    strength_matches = list(
        re.finditer(r"\b(\d+(?:\.\d+)?)\s*(mcg|ug|mg|g|ml|mL|%)\b", text, re.IGNORECASE)
    )
    for strength_match in strength_matches:
        unit = strength_match.group(2)
        nearby = text[
            max(0, strength_match.start() - 25) : strength_match.end() + 15
        ].lower()
        if unit.lower() == "g" and any(
            word in nearby for word in ("affected", "quantity")
        ):
            continue
        data["product_strength"] = f"{strength_match.group(1)} {unit.lower()}"
        break

    quantity_match = re.search(
        r"(?:affected\s+quantity|quantity\s+affected|affected|corresponds?\s+to)"
        r"\s*(?:is|of|:|=)?\s*(\d+(?:\.\d+)?)\s*"
        r"(capsules?|tablets?|kg|g|drums?|containers?|packs?|blisters?|bottles?|vials?)\b",
        text,
        re.IGNORECASE,
    )
    if not quantity_match and _category(text):
        quantity_match = re.search(
            r"\b(?:on|in|across)\s+(\d+(?:\.\d+)?)\s+"
            r"(?:(?:[A-Za-z][A-Za-z-]*)\s+){0,3}"
            r"(capsules?|tablets?|kg|drums?|containers?|packs?|blisters?|bottles?|vials?)\b",
            text,
            re.IGNORECASE,
        )
    if not quantity_match and explicit_api:
        quantity_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(kg)\b", text, re.IGNORECASE)
    if quantity_match:
        data["affected_quantity"] = _parse_number(quantity_match.group(1))
        data["quantity_unit"] = quantity_match.group(2).lower()

    container_match = re.search(
        r"\b(\d{1,3}|one|two|three|four|five)[ \t]+"
        r"(?:sealed[ \t]+)?(?:HDP[E]?[ \t]+)?"
        r"(?:sealed[ \t]+)?"
        r"(blister[ \t]+packs?|drums?|containers?|packs?|blisters?|bottles?|vials?)\b",
        text,
        re.IGNORECASE,
    )
    if container_match:
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
        raw_count = container_match.group(1).lower()
        data["number_of_containers"] = words.get(
            raw_count, int(raw_count) if raw_count.isdigit() else 0
        )
        packaging = re.sub(r"\s+", " ", container_match.group(2).lower())
        if re.search(r"\bhdpe?\b", container_match.group(0), re.IGNORECASE):
            data["packaging_type"] = f"HDPE {packaging}"
        else:
            data["packaging_type"] = packaging

    pack_size = _match(r"\b(\d+\s*x\s*\d+\s*(?:capsules?|tablets?)?)\b", text)
    if pack_size:
        data["pack_size"] = pack_size

    manufacturing_date = _match(
        rf"\b(?:manufactur(?:ed|ing)\s*(?:date)?|mfg\.?)\s*(?:on|is|:|=)?\s*({_DATE_FRAGMENT})",
        text,
    )
    expiry_date = _match(
        rf"\b(?:expiry|expiration|expiring|exp\.?)\s*(?:date)?\s*"
        rf"(?:on|is|:|=)?\s*({_DATE_FRAGMENT})",
        text,
    )
    retest_date = _match(
        rf"\b(?:retest)\s*(?:date)?\s*(?:on|is|:|=)?\s*({_DATE_FRAGMENT})",
        text,
    )
    if manufacturing_date:
        data["manufacturing_date"] = _normalise_date(manufacturing_date)
    if expiry_date:
        data["expiry_date"] = _normalise_date(expiry_date)
    if retest_date:
        data["retest_date"] = _normalise_date(retest_date)

    received_date = _value_after_line_label(
        text,
        r"(?:date\s+submitted|date\s+received|complaint\s+date|received\s+date)",
    )
    if not received_date:
        received_date = _match(
            rf"\b(?:received|reported|complaint\s+date)\s*"
            rf"(?:on|is|:|=)?\s*({_DATE_FRAGMENT})",
            text,
        )
    if not received_date:
        received_date = _match(rf"^\s*On\s+({_DATE_FRAGMENT})\b", text)
    if not received_date and source_type == "document":
        received_date = _match(r"^Date:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
    if received_date:
        data["received_date"] = _normalise_date(received_date)

    customer = _match(
        r"^(?:customer|complainant|organisation|organization)\s*:\s*"
        r"([^\n;]{2,100})$",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if not customer:
        customer = _match(
            r"\b([A-Z][A-Za-z0-9&.' -]{1,80}?"
            r"(?:Pharmacy|Hospital|Healthcare|Formulations|Laboratories|Laboratory|Labs|"
            r"Limited|Ltd\.?|Pvt\.?\s*Ltd\.?))\s+"
            r"(?:reported|reports|emailed|notified|raised|has reported)\b",
            text,
            0,
        )
    if not customer and source_type == "document":
        organisation_candidates = re.findall(
            r"^([A-Z][A-Za-z0-9&.' -]{2,120}"
            r"(?:Private\s+Limited|Pvt\.?\s*Ltd\.?|Limited|Ltd\.?|"
            r"Pharmacy|Hospital|Healthcare|Laboratories|Laboratory|Labs|"
            r"Inc\.?|LLC))$",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
        if organisation_candidates:
            customer = max(organisation_candidates, key=len).strip()
    if not customer and source_type == "document":
        from_header = _match(r"^From:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
        if from_header:
            customer = re.sub(r"\s*<[^>]+>\s*$", "", from_header).strip()
    if customer:
        data["customer_name"] = customer

    contact_person = _match(
        r"^(?:contact(?:\s+person)?|reported\s+by)\s*:\s*([^\n;]{2,100})$",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if not contact_person and source_type == "document":
        contact_person = _match(
            r"^((?:Dr|Mr|Mrs|Ms)\.?\s+[A-Z][A-Za-z.'-]+"
            r"(?:\s+[A-Z][A-Za-z.'-]+){0,3})$",
            text,
            re.MULTILINE,
        )
    if contact_person:
        data["contact_person"] = contact_person

    email = _match(r"\b([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})\b", text)
    if email:
        data["customer_email"] = email
    phone = _match(r"(?<!\w)(\+\d[\d ()-]{7,}\d)", text)
    if not phone:
        phone = _match(
            r"\b(?:phone|telephone|mobile|tel\.?)\s*(?:is|:|=)\s*"
            r"(\d[\d ()-]{7,}\d)",
            text,
        )
    if phone:
        data["customer_phone"] = phone

    explicit_source = _labelled_value(
        text,
        r"(?:complaint\s+source|source\s+of\s+(?:the\s+)?complaint|"
        r"reported\s+via|reporting\s+channel)",
        max_length=100,
    )
    if explicit_source:
        data["complaint_source"] = explicit_source

    originating_site_block = _labelled_value(
        text,
        r"(?:originating\s+site(?:\s*/\s*|\s+)(?:block|area)|"
        r"originating\s+site\s+block|site\s*/\s*block)",
        max_length=160,
    )
    if not originating_site_block:
        originating_site_block = _match(
            r"\b(?:originated|originating|reported)\s+(?:from|at)\s+"
            r"((?:site|plant|facility|block)\s+[A-Za-z0-9][^.;\n]{0,80})",
            text,
        )
    if originating_site_block:
        data["originating_site_block"] = originating_site_block

    impacted_non_product_materials = _labelled_value(
        text,
        r"(?:impacted\s+non[- ]product\s+materials?(?:\s*\(NPM\))?|"
        r"non[- ]product\s+materials?(?:\s*\(NPM\))?\s+impacted|"
        r"impacted\s+NPM)",
        max_length=240,
    )
    if (
        impacted_non_product_materials
        and re.match(
            r"^(?:none|no\b)", impacted_non_product_materials, re.IGNORECASE
        )
    ) or any(
        phrase in lowered
        for phrase in (
            "no non-product material was impacted",
            "no non-product materials were impacted",
            "no npm was impacted",
            "no npm impact",
        )
    ):
        impacted_non_product_materials = "None reported"
    elif not impacted_non_product_materials:
        impacted_non_product_materials = _match(
            r"\b(?:impacted|affected)\s+(?:non[- ]product\s+materials?|NPM)"
            r"\s*(?:include|are|is|:)?\s*([^.;\n]{2,200})",
            text,
        )
    if impacted_non_product_materials:
        data["impacted_non_product_materials"] = impacted_non_product_materials

    category = _category(text)
    if category:
        data["complaint_category"] = category

    discovery_date = _match(
        rf"\b(?:discovered|observed|noticed|found)\s*(?:on|is|:)?\s*({_DATE_FRAGMENT})",
        text,
    )
    if discovery_date:
        data["discovery_date"] = _normalise_date(discovery_date)

    storage = _match(
        r"\b(?:stored\s+(?:at|between)|storage\s+(?:was\s+)?"
        r"(?:controlled\s+)?at|storage\s+conditions?\s*:?)\s*"
        r"([^.;\n]{3,80})",
        text,
    )
    if storage:
        data["storage_conditions"] = storage

    if any(
        phrase in lowered
        for phrase in (
            "no patient use",
            "no capsules were dispensed",
            "no tablets were dispensed",
            "not dispensed",
            "not used in production",
            "no material was used",
            "no patient exposure",
        )
    ):
        data["patient_exposure"] = False
    elif any(
        phrase in lowered
        for phrase in ("patient used", "patient took", "was dispensed")
    ):
        data["patient_exposure"] = True

    negative_adverse_event = any(
        phrase in lowered
        for phrase in (
            "no adverse event",
            "no illness",
            "no injury",
            "no medical event",
        )
    ) or bool(
        re.search(
            r"\b(?:no|without)\b[^.;\n]{0,80}\b(?:adverse events?|illness|injury)\b",
            lowered,
        )
    )
    if negative_adverse_event:
        data["adverse_event_reported"] = False
    elif any(
        phrase in lowered
        for phrase in (
            "adverse event",
            "hospitalised",
            "hospitalized",
            "patient injury",
        )
    ):
        data["adverse_event_reported"] = True

    medical_outcome = _labelled_value(
        text,
        r"(?:medical\s+outcome|patient\s+outcome)",
        max_length=240,
    )
    if medical_outcome:
        data["medical_outcome"] = medical_outcome
    elif re.search(r"\b(?:patient\s+was\s+)?hospitali[sz]ed\b", lowered):
        data["medical_outcome"] = "Patient hospitalised"
        data["patient_exposure"] = True
    elif re.search(r"\b(?:patient\s+)?death\b|\bfatal(?:ity)?\b", lowered):
        data["medical_outcome"] = "Patient death reported"
        data["patient_exposure"] = True

    if (
        "sample is not available" in lowered
        or "samples are not available" in lowered
        or "no sample" in lowered
    ):
        data["sample_available"] = False
    elif re.search(
        r"\b(?:sample|samples|retained sample)\b[^.;\n]{0,50}\bavailable\b",
        lowered,
    ):
        data["sample_available"] = True
    if (
        "no photos" in lowered
        or "photos are not available" in lowered
        or "images are not available" in lowered
    ):
        data["photos_available"] = False
    elif re.search(
        r"\b(?:photo|photos|photograph|photographs|image|images)\b"
        r"[^.;\n]{0,70}\bavailable\b",
        lowered,
    ):
        data["photos_available"] = True

    actions = []
    if "quarantin" in lowered:
        actions.append("Affected stock quarantined")
    if re.search(
        r"\b(?:placed|put)\b[^.;\n]{0,35}\bon\s+(?:quality\s+)?hold\b",
        lowered,
    ):
        actions.append("Affected material placed on quality hold")
    elif re.search(r"\b(?:material|stock)\s+on\s+hold\b", lowered):
        actions.append("Affected material placed on hold")
    if "replacement" in lowered:
        actions.append("Replacement requested")
    if actions:
        data["initial_action"] = "; ".join(actions)

    if source_type == "document":
        source_channel = (
            "Email upload"
            if source_filename and source_filename.lower().endswith(".eml")
            else "Document upload"
        )
        data["received_via"] = source_channel
        if not explicit_source:
            data["complaint_source"] = source_channel
        data["source_filename"] = source_filename
    elif "email" in lowered or "emailed" in lowered:
        data["received_via"] = "Email"
        if not explicit_source:
            data["complaint_source"] = "Email"
    elif "phone" in lowered or "called" in lowered:
        data["received_via"] = "Phone"
        if not explicit_source:
            data["complaint_source"] = "Phone"
    elif not current.received_via:
        data["received_via"] = "Copilot"
        if not explicit_source and not current.complaint_source:
            reporter = str(data.get("customer_name") or current.customer_name or "")
            data["complaint_source"] = (
                "Pharmacy"
                if re.search(r"\bpharmacy\b", reporter, re.IGNORECASE)
                else "Copilot"
            )

    explicit_description = _match(
        r"(?:complaint\s+description|issue\s+description)\s*(?:is|:|=)\s*(.+)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if source_type == "document" and category:
        data["complaint_description"] = _concise_document_description(text, data)
    elif explicit_description:
        data["complaint_description"] = explicit_description[:4000]
    elif (
        category
        and (not existing_has_facts or source_type == "document")
        and not correction
    ):
        body = re.sub(
            r"^(?:From|To|Date|Subject):.*$",
            "",
            text,
            flags=re.IGNORECASE | re.MULTILINE,
        ).strip()
        data["complaint_description"] = body[:4000]

    return ComplaintPatch.model_validate(data)


@dataclass(frozen=True)
class ExtractionOutcome:
    patch: ComplaintPatch
    mode: str
    fallback_reason: str | None = None


class ExtractionEngine:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def extract(
        self,
        text: str,
        current: ComplaintData,
        source_filename: str | None = None,
        source_type: str = "chat",
    ) -> ExtractionOutcome:
        deterministic = deterministic_patch(
            text=text,
            current=current,
            source_filename=source_filename,
            source_type=source_type,
        )
        if not self.settings.llm_enabled:
            return ExtractionOutcome(patch=deterministic, mode="demo")

        try:
            llm_patch = ComplaintPatch.model_validate(
                self._extract_with_groq(
                    text=text,
                    current=current,
                    source_filename=source_filename,
                )
            )
            # Regex-confirmed values win over model output. This makes the demo
            # reproducible and keeps exact identifiers faithful to the source.
            merged = llm_patch.model_dump(exclude_none=True)
            merged.update(deterministic.model_dump(exclude_none=True))
            return ExtractionOutcome(
                patch=ComplaintPatch.model_validate(merged),
                mode="groq",
            )
        # Provider/network/schema failures should not break complaint intake;
        # the deterministic path is an intentional availability control.
        except Exception as exc:  # noqa: BLE001
            return ExtractionOutcome(
                patch=deterministic,
                mode="groq_fallback",
                fallback_reason=f"{type(exc).__name__}: {exc}",
            )

    def _extract_with_groq(
        self,
        text: str,
        current: ComplaintData,
        source_filename: str | None,
    ) -> ComplaintPatch:
        from langchain_groq import ChatGroq

        current_json = json.dumps(
            current.model_dump(mode="json", exclude={"status"}), indent=2
        )
        prompt = f"""
You extract pharmaceutical complaint facts into a JSON patch.

Rules:
- Return JSON only, matching the supplied schema.
- Include only facts explicitly present in the new source.
- Never invent a batch, date, quantity, customer, exposure, or outcome.
- A missing field means null; null preserves an existing field.
- For a correction, return only the fields explicitly corrected; preserve every
  other field by leaving it null.
- Use only keys declared by the ComplaintPatch schema. Never return status or
  other controlled-record metadata.
- Keep complaint_source/reporting channel separate from customer_name.
- Separate product_strength or API grade from affected_quantity and quantity_unit.
- Keep number_of_containers and packaging_type separate from affected quantity.
- Extract originating_site_block and impacted_non_product_materials only when stated.
- Classify product_type as API, FDF, or null only when the source supports it.
- Do not make regulatory, recall, root-cause, or severity decisions.

Current controlled record:
{current_json}

Source filename: {source_filename or "chat message"}
New source:
{text}
""".strip()
        llm = ChatGroq(
            api_key=self.settings.groq_api_key,
            model=self.settings.groq_model,
            temperature=0,
            timeout=self.settings.llm_timeout_seconds,
            max_retries=1,
        )
        structured = llm.with_structured_output(ComplaintPatch, method="json_mode")
        result = structured.invoke(prompt)
        if isinstance(result, ComplaintPatch):
            return result
        return ComplaintPatch.model_validate(result)
