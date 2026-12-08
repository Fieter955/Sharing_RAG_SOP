"""Layanan bisnis async untuk sesi percakapan dan tanya jawab berbasis pipeline RAG."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.rag_graph import run_rag_pipeline
from core.exceptions import NotFoundError
from models.chat import ChatMessage, ChatSession
from models.user import User
from schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ChatMessageResponse,
    ChatSessionDetailResponse,
    SourceChunk,
)


def _build_session_title(question: str) -> str:
    """Membentuk judul sesi singkat dari pertanyaan pertama pengguna.

    Args:
        question: Teks pertanyaan pertama pada sesi percakapan.

    Returns:
        Judul ringkas maksimal 80 karakter.
    """
    cleaned = " ".join(question.split()).strip()
    if len(cleaned) <= 80:
        return cleaned
    return f"{cleaned[:77]}..."


async def _get_owned_session(
    session_id: int,
    user_id: int,
    db: AsyncSession,
) -> ChatSession:
    """Mengambil sesi percakapan secara async sekaligus memastikan kepemilikan pengguna aktif.

    Args:
        session_id: Identifier unik sesi percakapan.
        user_id: ID pengguna terautentikasi pemilik sesi.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``ChatSession`` milik pengguna tersebut.

    Raises:
        NotFoundError: Jika sesi tidak ditemukan atau dimiliki pengguna lain.
    """
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise NotFoundError("Sesi percakapan tidak ditemukan.")
    return session


async def ask_question(
    user: User,
    payload: ChatAskRequest,
    db: AsyncSession,
) -> ChatAskResponse:
    """Memproses pertanyaan melalui pipeline LangGraph RAG async tanpa menahan lock DB saat LLM I/O.

    Args:
        user: Pengguna terautentikasi yang mengajukan pertanyaan.
        payload: Data pertanyaan dan ID sesi opsional.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``ChatAskResponse`` berisi jawaban LLM dan hingga 3 referensi chunk.

    Raises:
        NotFoundError: Jika ``session_id`` yang disertakan tidak ditemukan atau bukan milik pengguna.
        ExternalServiceError: Jika retrieval Qdrant atau pemanggilan OpenRouter gagal.
    """
    question_text = payload.question.strip()
    user_id = user.id
    target_session_id: int | None = None
    history: list[dict] = []

    if payload.session_id is not None:
        existing_session = await _get_owned_session(payload.session_id, user_id, db)
        prior_result = await db.execute(
            select(ChatMessage.role, ChatMessage.content)
            .where(ChatMessage.session_id == existing_session.id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(6)
        )
        prior_rows = list(reversed(prior_result.all()))
        history = [
            {"role": role, "content": content}
            for role, content in prior_rows
        ]
        target_session_id = existing_session.id

    if db.in_transaction():
        await db.commit()

    answer, retrieved_chunks = await run_rag_pipeline(
        question=question_text,
        history=history,
    )

    if target_session_id is not None:
        session = await _get_owned_session(target_session_id, user_id, db)
    else:
        session = ChatSession(
            user_id=user_id,
            title=_build_session_title(question_text),
        )
        db.add(session)
        await db.flush()

    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content=question_text,
        sources=[],
    )
    serialized_sources = [chunk.model_dump() for chunk in retrieved_chunks]
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=answer,
        sources=serialized_sources,
    )
    session.updated_at = datetime.now(timezone.utc)

    db.add(user_message)
    db.add(assistant_message)
    await db.commit()

    return ChatAskResponse(
        session_id=session.id,
        session_title=session.title,
        answer=answer,
        sources=retrieved_chunks,
        assistant_message_id=assistant_message.id,
    )


async def list_sessions(user: User, db: AsyncSession) -> list[ChatSession]:
    """Mengambil seluruh daftar sesi percakapan milik pengguna yang sedang masuk secara async.

    Args:
        user: Objek pengguna terautentikasi.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Daftar objek ``ChatSession`` terurut dari aktivitas paling baru.
    """
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
    )
    return list(result.scalars().all())


async def get_session_detail(
    user: User,
    session_id: int,
    db: AsyncSession,
) -> ChatSessionDetailResponse:
    """Mengambil detail sesi percakapan beserta seluruh riwayat pesan dan sitasinya secara async.

    Args:
        user: Objek pengguna terautentikasi.
        session_id: ID sesi percakapan yang diminta.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``ChatSessionDetailResponse`` lengkap dengan daftar pesan.

    Raises:
        NotFoundError: Jika sesi tidak ditemukan atau bukan milik pengguna.
    """
    session = await _get_owned_session(session_id, user.id, db)
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    messages = result.scalars().all()

    formatted_messages: list[ChatMessageResponse] = []
    for msg in messages:
        parsed_sources = [SourceChunk(**src) for src in (msg.sources or [])]
        formatted_messages.append(
            ChatMessageResponse(
                id=msg.id,
                role=msg.role,
                content=msg.content,
                sources=parsed_sources,
                created_at=msg.created_at,
            )
        )

    return ChatSessionDetailResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=formatted_messages,
    )


async def delete_session(user: User, session_id: int, db: AsyncSession) -> int:
    """Menghapus satu sesi percakapan beserta seluruh pesan di dalamnya secara async.

    Args:
        user: Objek pengguna terautentikasi.
        session_id: ID sesi percakapan yang akan dihapus.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        ID sesi percakapan yang berhasil dihapus.

    Raises:
        NotFoundError: Jika sesi tidak ditemukan atau bukan milik pengguna.
    """
    session = await _get_owned_session(session_id, user.id, db)
    await db.delete(session)
    await db.commit()
    return session_id
