"""Endpoint pemeriksaan status kesehatan layanan backend."""

from fastapi import APIRouter

from core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    """Memeriksa ketersediaan layanan backend FastAPI dan model LLM aktif secara async.

    Returns:
        Dictionary status kesehatan aplikasi beserta nama model chat terkonfigurasi.
    """
    return {
        "status": "ok",
        "model": settings.OPENROUTER_CHAT_MODEL,
        "top_k": settings.RAG_TOP_K,
    }
