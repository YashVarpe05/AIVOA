from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.ai.decision_support import (
    add_investigation_recommendations,
    apply_patch,
    assess_risk,
    check_completeness,
    compose_assistant_message,
    find_duplicates,
)
from app.ai.extraction import ExtractionEngine
from app.config import Settings
from app.schemas import (
    ComplaintData,
    CompletenessResult,
    DuplicateCandidate,
    FieldChange,
    GraphTraceStep,
    RiskAssessment,
)


class WorkflowState(TypedDict, total=False):
    session_id: str
    input_text: str
    source_type: str
    source_filename: str | None
    current_complaint: dict[str, Any]
    saved_complaints: list[dict[str, Any]]

    intent: str
    complaint: dict[str, Any]
    assessment: dict[str, Any]
    completeness: dict[str, Any]
    duplicates: list[dict[str, Any]]
    changes: list[dict[str, Any]]
    assistant_message: str
    trace: list[dict[str, Any]]
    mode: str
    fallback_reason: str | None


def _trace(
    state: WorkflowState,
    node: str,
    summary: str,
    status: Literal["completed", "skipped", "fallback"] = "completed",
) -> list[dict[str, Any]]:
    existing = list(state.get("trace") or [])
    existing.append(
        GraphTraceStep(node=node, status=status, summary=summary).model_dump(
            mode="json"
        )
    )
    return existing


def _route_intent(state: WorkflowState) -> dict[str, Any]:
    message = state["input_text"].lower()
    current = ComplaintData.model_validate(state.get("current_complaint") or {})
    has_record = bool(
        current.product_name or current.batch_number or current.complaint_description
    )
    review_phrases = (
        "what is missing",
        "what's missing",
        "show risk",
        "risk assessment",
        "summarise",
        "summarize",
        "possible duplicate",
        "root cause",
        "recommend capa",
    )
    correction_phrases = (
        "correction",
        "sorry",
        "actually",
        "update",
        "change",
        "instead",
    )
    if state.get("source_type") == "document":
        intent = "extract_document"
    elif has_record and any(phrase in message for phrase in review_phrases):
        intent = "review_complaint"
    elif (
        has_record
        and any(phrase in message for phrase in correction_phrases)
        or has_record
    ):
        intent = "edit_complaint"
    else:
        intent = "log_complaint"
    return {
        "intent": intent,
        "complaint": current.model_dump(mode="json"),
        "trace": _trace(
            state,
            "route_intent",
            f"Routed input to {intent.replace('_', ' ')}.",
        ),
    }


def _route_branch(state: WorkflowState) -> Literal["extract", "review"]:
    return "review" if state.get("intent") == "review_complaint" else "extract"


def build_complaint_graph(settings: Settings):
    extractor = ExtractionEngine(settings)

    def extract_fields(state: WorkflowState) -> dict[str, Any]:
        current = ComplaintData.model_validate(
            state.get("complaint") or state.get("current_complaint") or {}
        )
        outcome = extractor.extract(
            text=state["input_text"],
            current=current,
            source_filename=state.get("source_filename"),
            source_type=state.get("source_type", "chat"),
        )
        complaint, changes = apply_patch(current, outcome.patch)
        status: Literal["completed", "fallback"] = (
            "fallback" if outcome.mode == "groq_fallback" else "completed"
        )
        summary = f"Applied {len(changes)} explicit field update(s) using {outcome.mode} extraction."
        if outcome.fallback_reason:
            summary += " Groq was unavailable, so deterministic extraction preserved the workflow."
        return {
            "complaint": complaint.model_dump(mode="json"),
            "changes": [change.model_dump(mode="json") for change in changes],
            "mode": outcome.mode,
            "fallback_reason": outcome.fallback_reason,
            "trace": _trace(state, "extract_fields", summary, status),
        }

    def assess(state: WorkflowState) -> dict[str, Any]:
        complaint = ComplaintData.model_validate(state["complaint"])
        assessment = assess_risk(complaint)
        return {
            "assessment": assessment.model_dump(mode="json"),
            "trace": _trace(
                state,
                "risk_triage",
                (
                    "Generated a source-faithful complaint summary and an explainable "
                    f"provisional {assessment.provisional_severity.value} risk recommendation."
                ),
            ),
        }

    def completeness(state: WorkflowState) -> dict[str, Any]:
        complaint = ComplaintData.model_validate(state["complaint"])
        result = check_completeness(complaint)
        return {
            "completeness": result.model_dump(mode="json"),
            "trace": _trace(
                state,
                "completeness_check",
                f"Completeness is {result.score}% with {len(result.missing_required)} core gap(s).",
            ),
        }

    def duplicates(state: WorkflowState) -> dict[str, Any]:
        complaint = ComplaintData.model_validate(state["complaint"])
        result = find_duplicates(complaint, state.get("saved_complaints") or [])
        return {
            "duplicates": [candidate.model_dump(mode="json") for candidate in result],
            "trace": _trace(
                state,
                "duplicate_check",
                f"Found {len(result)} possible duplicate(s); no records were auto-linked.",
            ),
        }

    def recommendations(state: WorkflowState) -> dict[str, Any]:
        complaint = ComplaintData.model_validate(state["complaint"])
        assessment = RiskAssessment.model_validate(state["assessment"])
        result = add_investigation_recommendations(complaint, assessment)
        return {
            "assessment": result.model_dump(mode="json"),
            "trace": _trace(
                state,
                "investigation_support",
                (
                    f"Suggested {len(result.root_cause_recommendations)} investigation "
                    f"hypothesis(es) and {len(result.capa_recommendations)} CAPA option(s)."
                ),
            ),
        }

    def respond(state: WorkflowState) -> dict[str, Any]:
        complaint = ComplaintData.model_validate(state["complaint"])
        assessment = RiskAssessment.model_validate(state["assessment"])
        completeness_result = CompletenessResult.model_validate(state["completeness"])
        changes = [
            FieldChange.model_validate(change) for change in state.get("changes") or []
        ]
        duplicate_results = [
            DuplicateCandidate.model_validate(candidate)
            for candidate in state.get("duplicates") or []
        ]
        message = compose_assistant_message(
            complaint=complaint,
            assessment=assessment,
            completeness=completeness_result,
            changes=changes,
            duplicate_count=len(duplicate_results),
            intent=state["intent"],
        )
        return {
            "assistant_message": message,
            "trace": _trace(
                state,
                "compose_response",
                "Prepared a concise QA hand-off with explicit AI-review wording.",
            ),
        }

    graph = StateGraph(WorkflowState)
    graph.add_node("route_intent", _route_intent)
    graph.add_node("extract_fields", extract_fields)
    graph.add_node("risk_triage", assess)
    graph.add_node("completeness_check", completeness)
    graph.add_node("duplicate_check", duplicates)
    graph.add_node("investigation_support", recommendations)
    graph.add_node("compose_response", respond)

    graph.add_edge(START, "route_intent")
    graph.add_conditional_edges(
        "route_intent",
        _route_branch,
        {"extract": "extract_fields", "review": "risk_triage"},
    )
    graph.add_edge("extract_fields", "risk_triage")
    graph.add_edge("risk_triage", "completeness_check")
    graph.add_edge("completeness_check", "duplicate_check")
    graph.add_edge("duplicate_check", "investigation_support")
    graph.add_edge("investigation_support", "compose_response")
    graph.add_edge("compose_response", END)
    return graph.compile()
