"""Endpoint tanya jawab RAG async dan pengelolaan riwayat sesi percakapan."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from models.user import User
from schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ChatSessionDetailResponse,
    ChatSessionResponse,
)
from services.chat import (
    ask_question,
    delete_session,
    get_session_detail,
    list_sessions,
)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/ask", response_model=ChatAskResponse)
async def ask_rag(
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mengirim pertanyaan ke pipeline LangGraph RAG async dengan pengambilan 3 chunk relevan.

    Menghasilkan jawaban menggunakan model OpenRouter terkonfigurasi dan mengembalikan
    maksimal 3 chunk referensi agar dapat ditampilkan sebagai dropdown di antarmuka.

    Args:
        payload: Pertanyaan pengguna serta ``session_id`` opsional.
        current_user: Pengguna terautentikasi yang mengajukan pertanyaan.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Jawaban LLM beserta daftar hingga 3 sumber chunk referensi.
    """
    return await ask_question(user=current_user, payload=payload, db=db)


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def get_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mengambil daftar seluruh sesi percakapan milik pengguna yang sedang masuk.

    Args:
        current_user: Pengguna terautentikasi pemilik sesi percakapan.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Daftar ringkas sesi percakapan milik pengguna.
    """
    return await list_sessions(user=current_user, db=db)


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailResponse)
async def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mengambil riwayat lengkap pesan dan referensi chunk pada satu sesi percakapan.

    Args:
        session_id: ID sesi percakapan yang diminta.
        current_user: Pengguna terautentikasi pemilik sesi.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Detail sesi beserta seluruh pesan tanya jawab dan sitasi chunk-nya.
    """
    return await get_session_detail(user=current_user, session_id=session_id, db=db)


@router.delete("/sessions/{session_id}")
async def remove_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Menghapus satu sesi percakapan milik pengguna yang sedang masuk.

    Args:
        session_id: ID sesi percakapan yang akan dihapus.
        current_user: Pengguna terautentikasi pemilik sesi.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Dictionary konfirmasi penghapusan beserta ``deleted_id``.
    """
    deleted_id = await delete_session(user=current_user, session_id=session_id, db=db)
    return {
        "message": "Sesi percakapan berhasil dihapus.",
        "deleted_id": deleted_id,
    }
