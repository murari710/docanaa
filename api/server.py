"""FastAPI REST and SSE backend for AI-Powered Document Intelligence Assistant."""

import json
import os
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from api.auth import (
    AuthError,
    login_user,
    request_signup_otp,
    verify_session_token,
    verify_signup_and_create_user,
)

from config.gemini_client import (
    GeminiAPIError,
    GeminiAuthenticationError,
    GeminiMissingAPIKeyError,
    GeminiRateLimitError,
    GeminiTimeoutError,
)
from memory.conversation_manager import ConversationNotFoundError
from rag.assistant_service import DocumentAssistantService
from rag.exporter import ExportError
from rag.prompt_templates import AnswerStyle
from summarization.summarizer import SummarizationError


# --- Request Schemas ---

class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=120)


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1)
    question: str = Field(min_length=1, max_length=4000)
    document_ids: list[str] | None = None
    answer_style: AnswerStyle | None = None


class RegenerateRequest(BaseModel):
    document_ids: list[str] | None = None
    answer_style: AnswerStyle | None = None


class SummarizeRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1)


class ExportRequest(BaseModel):
    question: str = Field(default="Document Question", max_length=4000)
    answer: str = Field(min_length=1)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    format: Literal["txt", "pdf"] = "txt"


def _map_exception_to_http(exc: Exception) -> HTTPException:
    """Translate domain and Gemini exceptions into safe user-facing HTTP errors."""
    if isinstance(exc, ConversationNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, (ValueError, ExportError, SummarizationError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, (GeminiMissingAPIKeyError, GeminiAuthenticationError)):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, GeminiRateLimitError):
        return HTTPException(status_code=429, detail=str(exc))
    if isinstance(exc, GeminiTimeoutError):
        return HTTPException(status_code=504, detail=str(exc))
    if isinstance(exc, GeminiAPIError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail="An internal server error occurred.")


def create_app(service: DocumentAssistantService | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title="AI-Powered Document Intelligence Assistant API",
        version="0.1.0",
        description="Modular RAG backend powered by Gemini, ChromaDB, and SQLite.",
    )
    application.state.service = service

    default_origins = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    allowed_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", default_origins).split(",")
        if origin.strip()
    ]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_service(request: Request) -> DocumentAssistantService:
        if request.app.state.service is None:
            request.app.state.service = DocumentAssistantService()
        return request.app.state.service

    # --- Health & Stats ---

    @application.get("/api/health")
    def health(svc: DocumentAssistantService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_health()

    @application.get("/api/stats")
    def stats(svc: DocumentAssistantService = Depends(get_service)) -> dict[str, Any]:
        return svc.get_stats()

    # --- Auth (Gmail + Email OTP) ---

    class OtpRequestBody(BaseModel):
        email: str

    class SignupVerifyBody(BaseModel):
        email: str
        otp: str
        password: str

    class LoginBody(BaseModel):
        email: str
        password: str

    @application.post("/api/auth/signup/request-otp")
    def auth_request_otp(
        body: OtpRequestBody,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, str]:
        try:
            return request_signup_otp(svc.db, body.email)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    @application.post("/api/auth/signup/verify")
    def auth_signup_verify(
        body: SignupVerifyBody,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return verify_signup_and_create_user(svc.db, body.email, body.otp, body.password)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    @application.post("/api/auth/login")
    def auth_login(
        body: LoginBody,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return login_user(svc.db, body.email, body.password)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    @application.get("/api/auth/me")
    def auth_me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Not authenticated.")
        token = authorization.removeprefix("Bearer ").strip()
        try:
            return verify_session_token(token)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    # --- Documents ---

    @application.get("/api/documents")
    def list_documents(svc: DocumentAssistantService = Depends(get_service)) -> dict[str, Any]:
        return {"documents": svc.list_documents()}

    @application.post("/api/documents/upload")
    async def upload_documents(
        files: list[UploadFile] = File(...),
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        if not files:
            raise HTTPException(status_code=400, detail="No files provided for upload.")
        payload: list[tuple[str, bytes]] = []
        for upload in files:
            raw = await upload.read()
            payload.append((upload.filename or "unnamed", raw))
        try:
            return svc.upload_documents(payload)
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

    @application.delete("/api/documents/{document_id}")
    def delete_document(
        document_id: str,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        deleted = svc.delete_document(document_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
        return {"deleted": True, "document_id": document_id}

    # --- Conversations ---

    @application.get("/api/conversations")
    def list_conversations(svc: DocumentAssistantService = Depends(get_service)) -> dict[str, Any]:
        return {"conversations": svc.list_conversations()}

    @application.post("/api/conversations")
    def create_conversation(
        body: CreateConversationRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        return svc.create_conversation(title=body.title)

    @application.patch("/api/conversations/{conversation_id}")
    def rename_conversation(
        conversation_id: str,
        body: RenameConversationRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return svc.rename_conversation(conversation_id, body.title)
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

    @application.delete("/api/conversations/{conversation_id}")
    def delete_conversation(
        conversation_id: str,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        deleted = svc.delete_conversation(conversation_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
        return {"deleted": True, "conversation_id": conversation_id}

    @application.get("/api/conversations/{conversation_id}/messages")
    def get_messages(
        conversation_id: str,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return {"messages": svc.get_conversation_messages(conversation_id)}
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

    # --- Chat & Live SSE Processing ---

    @application.post("/api/chat")
    def chat(
        body: ChatRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return svc.ask_question(
                conversation_id=body.conversation_id,
                question=body.question,
                document_ids=body.document_ids,
                answer_style=body.answer_style,
            )
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

    @application.post("/api/chat/stream")
    def chat_stream(
        body: ChatRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> StreamingResponse:
        def _event_generator():
            for event in svc.stream_chat_events(
                conversation_id=body.conversation_id,
                question=body.question,
                document_ids=body.document_ids,
                answer_style=body.answer_style,
            ):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(_event_generator(), media_type="text/event-stream")

    @application.post("/api/chat/{conversation_id}/regenerate/stream")
    def regenerate_stream(
        conversation_id: str,
        body: RegenerateRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> StreamingResponse:
        try:
            last_question = svc.get_last_user_question(conversation_id)
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

        def _event_generator():
            for event in svc.stream_chat_events(
                conversation_id=conversation_id,
                question=last_question,
                document_ids=body.document_ids,
                answer_style=body.answer_style,
                skip_user_save=True,
            ):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(_event_generator(), media_type="text/event-stream")

    # --- Summarization ---

    @application.post("/api/summarize")
    def summarize(
        body: SummarizeRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            return svc.summarize_documents(body.document_ids)
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

    # --- Export ---

    @application.post("/api/export")
    def export_answer(
        body: ExportRequest,
        svc: DocumentAssistantService = Depends(get_service),
    ) -> Response:
        try:
            content = svc.export_answer(
                question=body.question,
                answer=body.answer,
                sources=body.sources,
                fmt=body.format,
            )
        except Exception as exc:
            raise _map_exception_to_http(exc) from exc

        media_type = "application/pdf" if body.format == "pdf" else "text/plain; charset=utf-8"
        filename = f"document-assistant-answer.{body.format}"
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # --- Serve built React frontend (single-service deployment) ---
    dist_dir = Path(__file__).resolve().parent.parent / "ui" / "dist"
    if dist_dir.is_dir():
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles

        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @application.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            target = (dist_dir / full_path).resolve()
            if full_path and target.is_file() and target.is_relative_to(dist_dir.resolve()):
                return FileResponse(target)
            return FileResponse(dist_dir / "index.html")

    return application


app = create_app()
