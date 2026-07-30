from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import (
    AuditEvent,
    ChatMessage,
    ComplaintRecord,
    SessionRecord,
    SourceDocument,
)
from app.schemas import (
    AuditEventOut,
    ChatMessageOut,
    ComplaintData,
    CompletenessResult,
    RiskAssessment,
    SavedComplaint,
    SavedComplaintSummary,
    Severity,
)


class ComplaintRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_session(self, session_id: str) -> SessionRecord | None:
        return self.db.get(SessionRecord, session_id)

    def get_or_create_session(self, session_id: str | None) -> SessionRecord:
        if session_id:
            existing = self.get_session(session_id)
            if existing:
                return existing
            resolved_id = session_id
        else:
            resolved_id = str(uuid4())
        record = SessionRecord(
            id=resolved_id,
            current_complaint=ComplaintData().model_dump(mode="json"),
        )
        self.db.add(record)
        self.db.flush()
        return record

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        source_filename: str | None = None,
    ) -> ChatMessage:
        message = ChatMessage(
            session_id=session_id,
            role=role,
            content=content,
            source_filename=source_filename,
        )
        self.db.add(message)
        self.db.flush()
        return message

    def add_audit(
        self,
        session_id: str,
        event_type: str,
        *,
        field_name: str | None = None,
        before_value: Any | None = None,
        after_value: Any | None = None,
        reason: str | None = None,
        actor: str = "copilot",
        event_data: dict[str, Any] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            session_id=session_id,
            event_type=event_type,
            field_name=field_name,
            before_value=before_value,
            after_value=after_value,
            reason=reason,
            actor=actor,
            event_data=event_data or {},
        )
        self.db.add(event)
        self.db.flush()
        return event

    def add_document(
        self,
        *,
        session_id: str,
        filename: str,
        content_type: str,
        sha256: str,
        size_bytes: int,
        extracted_text: str,
        source_bytes: bytes,
    ) -> SourceDocument:
        document = SourceDocument(
            session_id=session_id,
            filename=filename,
            content_type=content_type,
            sha256=sha256,
            size_bytes=size_bytes,
            extracted_text=extracted_text,
            source_bytes=source_bytes,
        )
        self.db.add(document)
        self.db.flush()
        return document

    def update_session(
        self,
        record: SessionRecord,
        *,
        complaint: dict[str, Any],
        assessment: dict[str, Any],
        completeness: dict[str, Any],
        duplicates: list[dict[str, Any]],
        changes: list[dict[str, Any]],
        trace: list[dict[str, Any]],
        assistant_message: str,
        mode: str,
    ) -> None:
        record.current_complaint = complaint
        record.assessment = assessment
        record.completeness = completeness
        record.duplicates = duplicates
        record.last_changes = changes
        record.last_trace = trace
        record.assistant_message = assistant_message
        record.mode = mode
        record.updated_at = datetime.now(UTC)
        self.db.add(record)

    def duplicate_source_rows(self, exclude_session_id: str) -> list[dict[str, Any]]:
        rows = self.db.scalars(
            select(ComplaintRecord)
            .where(ComplaintRecord.session_id != exclude_session_id)
            .order_by(desc(ComplaintRecord.updated_at))
            .limit(200)
        ).all()
        return [
            {
                "id": row.id,
                "complaint_number": row.complaint_number,
                "status": row.status,
                "complaint": row.complaint,
            }
            for row in rows
        ]

    def save_session_complaint(self, session: SessionRecord) -> ComplaintRecord:
        record = self.db.scalar(
            select(ComplaintRecord).where(ComplaintRecord.session_id == session.id)
        )
        if record is None:
            record = ComplaintRecord(
                complaint_number=f"PENDING-{uuid4().hex[:12].upper()}",
                session_id=session.id,
                version=1,
                complaint=session.current_complaint,
                assessment=session.assessment,
                completeness=session.completeness,
            )
            self.db.add(record)
            self.db.flush()
            record.complaint_number = f"CMP-{datetime.now(UTC).year}-{record.id:05d}"
        else:
            record.version += 1
            record.complaint = session.current_complaint
            record.assessment = session.assessment
            record.completeness = session.completeness
            record.updated_at = datetime.now(UTC)
        self.db.add(record)
        self.db.flush()
        return record

    def list_complaints(
        self, *, limit: int = 50, offset: int = 0
    ) -> list[ComplaintRecord]:
        return list(
            self.db.scalars(
                select(ComplaintRecord)
                .order_by(desc(ComplaintRecord.updated_at))
                .limit(limit)
                .offset(offset)
            ).all()
        )

    def list_messages(self, session_id: str) -> list[ChatMessageOut]:
        rows = self.db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id)
        ).all()
        return [ChatMessageOut.model_validate(row) for row in rows]

    def list_audit(self, session_id: str) -> list[AuditEventOut]:
        rows = self.db.scalars(
            select(AuditEvent)
            .where(AuditEvent.session_id == session_id)
            .order_by(AuditEvent.id)
        ).all()
        return [AuditEventOut.model_validate(row) for row in rows]


def saved_complaint_from_row(row: ComplaintRecord) -> SavedComplaint:
    return SavedComplaint(
        id=row.id,
        complaint_number=row.complaint_number,
        session_id=row.session_id,
        version=row.version,
        status=row.status,
        complaint=ComplaintData.model_validate(row.complaint),
        assessment=RiskAssessment.model_validate(row.assessment),
        completeness=CompletenessResult.model_validate(row.completeness),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def summary_from_row(row: ComplaintRecord) -> SavedComplaintSummary:
    complaint = ComplaintData.model_validate(row.complaint)
    assessment = RiskAssessment.model_validate(row.assessment)
    completeness = CompletenessResult.model_validate(row.completeness)
    return SavedComplaintSummary(
        id=row.id,
        complaint_number=row.complaint_number,
        session_id=row.session_id,
        status=row.status,
        version=row.version,
        customer_name=complaint.customer_name,
        product_name=complaint.product_name,
        batch_number=complaint.batch_number,
        severity=assessment.provisional_severity or Severity.UNKNOWN,
        completeness_score=completeness.score,
        updated_at=row.updated_at,
    )
