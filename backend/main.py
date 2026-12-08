"""Entry point utama aplikasi FastAPI SharingRAG berbasis async non-blocking."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ai.chunker import close_chunker_executors
from ai.embeddings import close_embeddings_client, warmup_embeddings_client
from ai.llm import close_chat_llm_client, warmup_chat_llm_client
from ai.vectorstore import close_qdrant_client
from api.routes.auth import router as auth_router
from api.routes.chat import router as chat_router
from api.routes.document import router as document_router
from api.routes.health import router as health_router
from api.routes.user import router as user_router
from core.config import settings
from core.exceptions import (
    DuplicateDataError,
    ExternalServiceError,
    ForbiddenError,
    InvalidArgumentError,
    InvalidCredentialsError,
    NotFoundError,
    UnAuthorizedError,
)
from core.security import close_password_executor
from db.base import Base
from db.session import AsyncSessionLocal, engine
from models.chat import ChatMessage, ChatSession
from models.document import Document
from models.user import User
from services.user import ensure_initial_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Menginisialisasi tabel database serta admin awal saat startup dan menutup pool saat shutdown.

    Args:
        app: Instansi aplikasi FastAPI yang sedang dijalankan.

    Yields:
        Kontrol siklus hidup aplikasi selama server berjalan.
    """
    registered_models = (User, Document, ChatSession, ChatMessage)
    if registered_models:
        async with engine.begin() as conn:
            if engine.dialect.name == "postgresql":
                await conn.execute(text("SELECT pg_advisory_xact_lock(84729104)"))
            await conn.run_sync(Base.metadata.create_all)
            if engine.dialect.name == "postgresql":
                await conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_chat_sessions_user_updated_id "
                        "ON chat_sessions (user_id, updated_at, id)"
                    )
                )
                await conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_chat_messages_session_created_id "
                        "ON chat_messages (session_id, created_at, id)"
                    )
                )
        async with AsyncSessionLocal() as db:
            await ensure_initial_admin(db)
        await asyncio.to_thread(warmup_embeddings_client)
        await asyncio.to_thread(warmup_chat_llm_client)
    try:
        yield
    finally:
        await close_qdrant_client()
        await close_embeddings_client()
        await close_chat_llm_client()
        close_chunker_executors()
        close_password_executor()
        await engine.dispose()


app = FastAPI(
    title="SharingRAG API",
    description="Layanan Backend RAG Async dengan FastAPI, Qdrant, PostgreSQL, dan LangGraph.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOST,
)


@app.exception_handler(DuplicateDataError)
async def duplicate_data_error_handler(request: Request, exc: DuplicateDataError) -> JSONResponse:
    """Memetakan ``DuplicateDataError`` menjadi respons HTTP 409 Conflict.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``DuplicateDataError``.

    Returns:
        Respons JSON dengan kode status 409.
    """
    return JSONResponse(status_code=409, content={"detail": exc.detail})


@app.exception_handler(InvalidArgumentError)
async def invalid_argument_error_handler(request: Request, exc: InvalidArgumentError) -> JSONResponse:
    """Memetakan ``InvalidArgumentError`` menjadi respons HTTP 400 Bad Request.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``InvalidArgumentError``.

    Returns:
        Respons JSON dengan kode status 400.
    """
    return JSONResponse(status_code=400, content={"detail": exc.detail})


@app.exception_handler(NotFoundError)
async def not_found_error_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    """Memetakan ``NotFoundError`` menjadi respons HTTP 404 Not Found.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``NotFoundError``.

    Returns:
        Respons JSON dengan kode status 404.
    """
    return JSONResponse(status_code=404, content={"detail": exc.detail})


@app.exception_handler(InvalidCredentialsError)
async def invalid_credentials_error_handler(
    request: Request,
    exc: InvalidCredentialsError,
) -> JSONResponse:
    """Memetakan ``InvalidCredentialsError`` menjadi respons HTTP 401 Unauthorized.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``InvalidCredentialsError``.

    Returns:
        Respons JSON dengan kode status 401 dan header Bearer.
    """
    return JSONResponse(
        status_code=401,
        headers={"WWW-Authenticate": "Bearer"},
        content={"detail": exc.detail},
    )


@app.exception_handler(UnAuthorizedError)
async def un_authorized_error_handler(request: Request, exc: UnAuthorizedError) -> JSONResponse:
    """Memetakan ``UnAuthorizedError`` menjadi respons HTTP 401 Unauthorized.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``UnAuthorizedError``.

    Returns:
        Respons JSON dengan kode status 401 dan header Bearer.
    """
    return JSONResponse(
        status_code=401,
        headers={"WWW-Authenticate": "Bearer"},
        content={"detail": exc.detail},
    )


@app.exception_handler(ForbiddenError)
async def forbidden_error_handler(request: Request, exc: ForbiddenError) -> JSONResponse:
    """Memetakan ``ForbiddenError`` menjadi respons HTTP 403 Forbidden.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``ForbiddenError``.

    Returns:
        Respons JSON dengan kode status 403.
    """
    return JSONResponse(status_code=403, content={"detail": exc.detail})


@app.exception_handler(ExternalServiceError)
async def external_service_error_handler(request: Request, exc: ExternalServiceError) -> JSONResponse:
    """Memetakan ``ExternalServiceError`` menjadi respons HTTP 502 Bad Gateway.

    Args:
        request: Objek permintaan HTTP masuk.
        exc: Instansi exception domain ``ExternalServiceError``.

    Returns:
        Respons JSON dengan kode status 502.
    """
    return JSONResponse(status_code=502, content={"detail": exc.detail})


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(user_router)
app.include_router(document_router)
app.include_router(chat_router)
