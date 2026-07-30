from __future__ import annotations

from sqlalchemy.orm import Session

from app.ai.graph import build_complaint_graph
from app.config import Settings
from app.document_parser import ExtractedDocument, extract_document
from app.repository import (
    ComplaintRepository,
    saved_complaint_from_row,
    summary_from_row,
)
from app.schemas import (
    AuditEventOut,
    ChatMessageOut,
    ComplaintData,
    CopilotResponse,
    SavedComplaint,
    SavedComplaintSummary,
)


class SessionNotFoundError(LookupError):
    pass


class EmptyComplaintError(ValueError):
    pass


class ComplaintService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.settings = settings
        self.repo = ComplaintRepository(db)
        self.graph = build_complaint_graph(settings)

    def process_chat(
        self,
        *,
        message: str,
        session_id: str | None = None,
    ) -> CopilotResponse:
        session = self.repo.get_or_create_session(session_id)
        self.repo.add_message(session.id, "user", message)
        return self._run(
            session_id=session.id,
            input_text=message,
            source_type="chat",
            source_filename=None,
            audit_reason=message,
        )

    def process_upload(
        self,
        *,
        filename: str,
        content_type: str | None,
        data: bytes,
        session_id: str | None = None,
        message: str | None = None,
    ) -> CopilotResponse:
        extracted = extract_document(filename, content_type, data, self.settings)
        session = self.repo.get_or_create_session(session_id)
        self._persist_document(session.id, extracted)
        user_content = (
            message.strip()
            if message and message.strip()
            else (f"Uploaded {extracted.filename} for complaint extraction.")
        )
        self.repo.add_message(
            session.id,
            "user",
            user_content,
            source_filename=extracted.filename,
        )
        combined = extracted.text
        if message and message.strip():
            combined = f"{extracted.text}\n\nUser note/correction:\n{message.strip()}"
        return self._run(
            session_id=session.id,
            input_text=combined,
            source_type="document",
            source_filename=extracted.filename,
            audit_reason=user_content,
        )

    def _persist_document(self, session_id: str, extracted: ExtractedDocument) -> None:
        document = self.repo.add_document(
            session_id=session_id,
            filename=extracted.filename,
            content_type=extracted.content_type,
            sha256=extracted.sha256,
            size_bytes=extracted.size_bytes,
            extracted_text=extracted.text,
            source_bytes=extracted.source_bytes,
        )
        self.repo.add_audit(
            session_id,
            "source.uploaded",
            actor="user",
            reason=f"Uploaded {extracted.filename}",
            event_data={
                "document_id": document.id,
                "filename": extracted.filename,
                "sha256": extracted.sha256,
                "size_bytes": extracted.size_bytes,
            },
        )

    def _run(
        self,
        *,
        session_id: str,
        input_text: str,
        source_type: str,
        source_filename: str | None,
        audit_reason: str,
    ) -> CopilotResponse:
        session = self.repo.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)

        initial_mode = "groq" if self.settings.llm_enabled else "demo"
        state = self.graph.invoke(
            {
                "session_id": session.id,
                "input_text": input_text,
                "source_type": source_type,
                "source_filename": source_filename,
                "current_complaint": session.current_complaint
                or ComplaintData().model_dump(mode="json"),
                "saved_complaints": self.repo.duplicate_source_rows(session.id),
                "changes": [],
                "trace": [],
                "mode": initial_mode,
            }
        )
        response = CopilotResponse.model_validate(
            {
                "session_id": session.id,
                "complaint": state["complaint"],
                "assessment": state["assessment"],
                "completeness": state["completeness"],
                "duplicates": state.get("duplicates") or [],
                "changes": state.get("changes") or [],
                "assistant_message": state["assistant_message"],
                "trace": state["trace"],
                "mode": state.get("mode", initial_mode),
            }
        )

        self.repo.update_session(
            session,
            complaint=response.complaint.model_dump(mode="json"),
            assessment=response.assessment.model_dump(mode="json"),
            completeness=response.completeness.model_dump(mode="json"),
            duplicates=[
                duplicate.model_dump(mode="json") for duplicate in response.duplicates
            ],
            changes=[change.model_dump(mode="json") for change in response.changes],
            trace=[step.model_dump(mode="json") for step in response.trace],
            assistant_message=response.assistant_message,
            mode=response.mode,
        )
        for change in response.changes:
            self.repo.add_audit(
                session.id,
                "field.updated",
                field_name=change.field,
                before_value=change.before,
                after_value=change.after,
                reason=audit_reason[:2000],
                event_data={
                    "source": change.source,
                    "source_filename": source_filename,
                },
            )
        self.repo.add_audit(
            session.id,
            "workflow.completed",
            reason=audit_reason[:2000],
            event_data={
                "intent": state.get("intent"),
                "mode": response.mode,
                "trace": [step.model_dump(mode="json") for step in response.trace],
                "fallback_reason": state.get("fallback_reason"),
            },
        )
        self.repo.add_message(
            session.id,
            "assistant",
            response.assistant_message,
            source_filename=source_filename,
        )
        return response

    def get_session_state(self, session_id: str) -> CopilotResponse:
        session = self.repo.get_session(session_id)
        if session is None or not session.assessment or not session.completeness:
            raise SessionNotFoundError(session_id)
        return CopilotResponse.model_validate(
            {
                "session_id": session.id,
                "complaint": session.current_complaint,
                "assessment": session.assessment,
                "completeness": session.completeness,
                "duplicates": session.duplicates or [],
                "changes": session.last_changes or [],
                "assistant_message": session.assistant_message,
                "trace": session.last_trace or [],
                "mode": session.mode,
            }
        )

    def save_complaint(self, session_id: str) -> SavedComplaint:
        session = self.repo.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)
        complaint = ComplaintData.model_validate(session.current_complaint)
        if not complaint.product_name and not complaint.complaint_description:
            raise EmptyComplaintError("There is no complaint content to save.")
        row = self.repo.save_session_complaint(session)
        self.repo.add_audit(
            session.id,
            "complaint.saved",
            actor="user",
            reason="Draft deliberately saved for QA review.",
            event_data={
                "complaint_id": row.id,
                "complaint_number": row.complaint_number,
                "version": row.version,
            },
        )
        return saved_complaint_from_row(row)

    def list_complaints(
        self, *, limit: int, offset: int
    ) -> list[SavedComplaintSummary]:
        return [
            summary_from_row(row)
            for row in self.repo.list_complaints(limit=limit, offset=offset)
        ]

    def list_messages(self, session_id: str) -> list[ChatMessageOut]:
        if self.repo.get_session(session_id) is None:
            raise SessionNotFoundError(session_id)
        return self.repo.list_messages(session_id)

    def list_audit(self, session_id: str) -> list[AuditEventOut]:
        if self.repo.get_session(session_id) is None:
            raise SessionNotFoundError(session_id)
        return self.repo.list_audit(session_id)
