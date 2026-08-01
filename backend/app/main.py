from collections.abc import Generator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import Database
from app.document_parser import DocumentExtractionError
from app.schemas import (
    AuditEventOut,
    ChatMessageOut,
    ChatRequest,
    CopilotResponse,
    HealthResponse,
    SavedComplaint,
    SavedComplaintSummary,
)
from app.services import (
    ComplaintService,
    EmptyComplaintError,
    SessionNotFoundError,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    database = Database(resolved_settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        database.create_all()
        yield
        database.dispose()

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "AI-assisted pharmaceutical complaint intake. All AI risk and "
            "investigation outputs require authorised human review."
        ),
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        if resolved_settings.environment.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    def get_db(request: Request) -> Generator[Session, None, None]:
        with request.app.state.database.session() as db:
            yield db

    def get_runtime_settings(request: Request) -> Settings:
        return request.app.state.settings

    DbDependency = Annotated[Session, Depends(get_db)]
    SettingsDependency = Annotated[Settings, Depends(get_runtime_settings)]

    def service(db: Session, runtime_settings: Settings) -> ComplaintService:
        return ComplaintService(db=db, settings=runtime_settings)

    def not_found(exc: SessionNotFoundError) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Copilot session '{exc.args[0]}' was not found.",
        )

    def health_payload(db: Session, runtime_settings: Settings) -> HealthResponse:
        db.execute(text("SELECT 1"))
        return HealthResponse(
            status="ok",
            service=runtime_settings.app_name,
            version=runtime_settings.app_version,
            database=db.get_bind().dialect.name,
            ai_mode="groq" if runtime_settings.llm_enabled else "demo",
            model=runtime_settings.groq_model,
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health_alias(
        db: DbDependency, runtime_settings: SettingsDependency
    ) -> HealthResponse:
        return health_payload(db, runtime_settings)

    @app.get(
        f"{resolved_settings.api_prefix}/health",
        response_model=HealthResponse,
        tags=["system"],
    )
    def health(
        db: DbDependency, runtime_settings: SettingsDependency
    ) -> HealthResponse:
        return health_payload(db, runtime_settings)

    @app.post(
        f"{resolved_settings.api_prefix}/copilot/chat",
        response_model=CopilotResponse,
        tags=["copilot"],
    )
    def chat(
        body: ChatRequest,
        db: DbDependency,
        runtime_settings: SettingsDependency,
    ) -> CopilotResponse:
        return service(db, runtime_settings).process_chat(
            session_id=body.session_id,
            message=body.message,
        )

    @app.post(
        f"{resolved_settings.api_prefix}/copilot/upload",
        response_model=CopilotResponse,
        tags=["copilot"],
    )
    async def upload(
        db: DbDependency,
        runtime_settings: SettingsDependency,
        file: Annotated[UploadFile, File(description="PDF, EML, or TXT complaint")],
        session_id: Annotated[str | None, Form()] = None,
        message: Annotated[str | None, Form()] = None,
    ) -> CopilotResponse:
        if session_id is not None and not 1 <= len(session_id) <= 64:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="session_id must contain 1 to 64 characters.",
            )
        if message is not None and len(message) > 60_000:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="message exceeds 60,000 characters.",
            )
        data = await file.read(runtime_settings.max_upload_bytes + 1)
        await file.close()
        try:
            return service(db, runtime_settings).process_upload(
                session_id=session_id,
                filename=file.filename or "upload",
                content_type=file.content_type,
                data=data,
                message=message,
            )
        except DocumentExtractionError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

    @app.get(
        f"{resolved_settings.api_prefix}/sessions/{{session_id}}",
        response_model=CopilotResponse,
        tags=["sessions"],
    )
    def get_session(
        session_id: str,
        db: DbDependency,
        runtime_settings: SettingsDependency,
    ) -> CopilotResponse:
        try:
            return service(db, runtime_settings).get_session_state(session_id)
        except SessionNotFoundError as exc:
            raise not_found(exc) from exc

    @app.get(
        f"{resolved_settings.api_prefix}/sessions/{{session_id}}/messages",
        response_model=list[ChatMessageOut],
        tags=["sessions"],
    )
    def messages(
        session_id: str,
        db: DbDependency,
        runtime_settings: SettingsDependency,
    ) -> list[ChatMessageOut]:
        try:
            return service(db, runtime_settings).list_messages(session_id)
        except SessionNotFoundError as exc:
            raise not_found(exc) from exc

    @app.get(
        f"{resolved_settings.api_prefix}/sessions/{{session_id}}/audit",
        response_model=list[AuditEventOut],
        tags=["sessions"],
    )
    def audit(
        session_id: str,
        db: DbDependency,
        runtime_settings: SettingsDependency,
    ) -> list[AuditEventOut]:
        try:
            return service(db, runtime_settings).list_audit(session_id)
        except SessionNotFoundError as exc:
            raise not_found(exc) from exc

    @app.post(
        f"{resolved_settings.api_prefix}/complaints/{{session_id}}/save",
        response_model=SavedComplaint,
        status_code=status.HTTP_200_OK,
        tags=["complaints"],
    )
    def save_complaint(
        session_id: str,
        db: DbDependency,
        runtime_settings: SettingsDependency,
    ) -> SavedComplaint:
        try:
            return service(db, runtime_settings).save_complaint(session_id)
        except SessionNotFoundError as exc:
            raise not_found(exc) from exc
        except EmptyComplaintError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc

    @app.get(
        f"{resolved_settings.api_prefix}/complaints",
        response_model=list[SavedComplaintSummary],
        tags=["complaints"],
    )
    def list_complaints(
        db: DbDependency,
        runtime_settings: SettingsDependency,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[SavedComplaintSummary]:
        return service(db, runtime_settings).list_complaints(
            limit=limit,
            offset=offset,
        )

    if resolved_settings.frontend_dist_dir is not None:
        frontend_dist = resolved_settings.frontend_dist_dir.resolve()
        if not frontend_dist.is_dir():
            raise RuntimeError(
                f"Configured frontend build directory does not exist: {frontend_dist}"
            )
        app.mount(
            "/",
            StaticFiles(directory=frontend_dist, html=True),
            name="frontend",
        )
    else:

        @app.get("/", include_in_schema=False)
        def root() -> dict[str, str]:
            return {
                "service": resolved_settings.app_name,
                "docs": "/docs",
                "health": "/api/health",
            }

    return app


app = create_app()
