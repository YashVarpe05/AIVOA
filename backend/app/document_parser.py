from __future__ import annotations

import hashlib
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import Settings


class DocumentExtractionError(ValueError):
    pass


@dataclass(frozen=True)
class ExtractedDocument:
    filename: str
    content_type: str
    sha256: str
    size_bytes: int
    text: str
    source_bytes: bytes


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if cleaned:
            self.parts.append(cleaned)

    def text(self) -> str:
        return "\n".join(self.parts)


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise DocumentExtractionError(
                    "The PDF is password-protected and cannot be read."
                ) from exc
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except (PdfReadError, OSError, ValueError) as exc:
        raise DocumentExtractionError(
            "The uploaded PDF is invalid or unreadable."
        ) from exc
    return "\n\n".join(page for page in pages if page)


def _extract_eml(data: bytes) -> str:
    try:
        message = BytesParser(policy=policy.default).parsebytes(data)
    except Exception as exc:
        raise DocumentExtractionError("The uploaded email file is invalid.") from exc

    header_lines = []
    for label in ("From", "To", "Date", "Subject"):
        value = message.get(label)
        if value:
            header_lines.append(f"{label}: {value}")

    plain_parts: list[str] = []
    html_parts: list[str] = []
    parts = message.walk() if message.is_multipart() else [message]
    for part in parts:
        if part.get_content_disposition() == "attachment":
            continue
        content_type = part.get_content_type()
        if content_type not in {"text/plain", "text/html"}:
            continue
        try:
            body = part.get_content()
        except (LookupError, UnicodeDecodeError):
            payload = part.get_payload(decode=True) or b""
            body = _decode_text(payload)
        if not isinstance(body, str):
            continue
        if content_type == "text/plain":
            plain_parts.append(body.strip())
        else:
            parser = _HTMLTextExtractor()
            parser.feed(body)
            html_parts.append(parser.text())

    body_parts = plain_parts or html_parts
    return "\n".join(header_lines + [part for part in body_parts if part])


def extract_document(
    filename: str,
    content_type: str | None,
    data: bytes,
    settings: Settings,
) -> ExtractedDocument:
    safe_name = settings.safe_filename(filename or "upload")
    extension = Path(safe_name).suffix.lower()
    if extension not in settings.allowed_upload_extensions:
        raise DocumentExtractionError(
            f"Unsupported file type. Upload {settings.upload_extensions_display}."
        )
    if not data:
        raise DocumentExtractionError("The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise DocumentExtractionError(
            f"The uploaded file exceeds the {max_mb} MB limit."
        )

    if extension == ".pdf":
        text = _extract_pdf(data)
    elif extension == ".eml":
        text = _extract_eml(data)
    else:
        text = _decode_text(data)

    text = text.replace("\x00", "").strip()
    if not text:
        hint = " OCR is outside this demo's scope." if extension == ".pdf" else ""
        raise DocumentExtractionError(
            f"No extractable text was found in the file.{hint}"
        )
    if len(text) > settings.max_extracted_characters:
        text = text[: settings.max_extracted_characters]

    return ExtractedDocument(
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        text=text,
        source_bytes=data,
    )
