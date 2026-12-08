"""Konfigurasi klien model bahasa LLM pada OpenRouter."""

from functools import lru_cache
import threading

import httpx
from langchain_openai import ChatOpenAI

from ai.embeddings import validate_openrouter_key
from core.config import settings
from core.exceptions import ExternalServiceError

_llm_http_lock = threading.Lock()
_llm_http_client: httpx.AsyncClient | None = None


def _get_llm_http_client() -> httpx.AsyncClient:
    """Mengambil klien ``httpx.AsyncClient`` bersama untuk pool koneksi chat LLM OpenRouter.

    Returns:
        Instansi ``httpx.AsyncClient`` dengan batas keep-alive tinggi dan timeout eksplisit.
    """
    global _llm_http_client
    with _llm_http_lock:
        if _llm_http_client is None or _llm_http_client.is_closed:
            _llm_http_client = httpx.AsyncClient(
                limits=httpx.Limits(
                    max_connections=100,
                    max_keepalive_connections=settings.OPENROUTER_MAX_KEEPALIVE_CONNECTIONS,
                    keepalive_expiry=30.0,
                ),
                timeout=httpx.Timeout(
                    timeout=settings.EXTERNAL_HTTP_TIMEOUT,
                    connect=10.0,
                    pool=15.0,
                ),
            )
        return _llm_http_client


@lru_cache(maxsize=4)
def _build_chat_llm(
    api_key: str,
    model: str,
    base_url: str,
    timeout: float,
    max_retries: int,
) -> ChatOpenAI:
    """Membangun dan menyimpan cache instansi ``ChatOpenAI`` untuk berbagi koneksi HTTP async.

    Args:
        api_key: Kunci API OpenRouter tervalidasi.
        model: Nama model LLM pada OpenRouter.
        base_url: URL dasar endpoint OpenRouter.
        timeout: Batas waktu tunggu permintaan HTTP dalam detik.
        max_retries: Jumlah percobaan ulang maksimum saat request gagal sementara.

    Returns:
        Instansi ``ChatOpenAI`` yang siap dipakai secara konkuren dengan ``ainvoke``.
    """
    return ChatOpenAI(
        model=model,
        base_url=base_url,
        api_key=api_key,
        temperature=0.2,
        timeout=timeout,
        max_retries=max_retries,
        http_async_client=_get_llm_http_client(),
        default_headers={
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "SharingRAG",
        },
    )


def get_chat_llm() -> ChatOpenAI:
    """Mengambil instansi ``ChatOpenAI`` ter-cache yang terhubung ke model DeepSeek di OpenRouter.

    Returns:
        Objek ``ChatOpenAI`` dengan model ``settings.OPENROUTER_CHAT_MODEL``.

    Raises:
        ExternalServiceError: Jika kunci API OpenRouter belum dikonfigurasi.
    """
    api_key = validate_openrouter_key()
    return _build_chat_llm(
        api_key=api_key,
        model=settings.OPENROUTER_CHAT_MODEL,
        base_url=settings.OPENROUTER_BASE_URL,
        timeout=settings.EXTERNAL_HTTP_TIMEOUT,
        max_retries=max(0, settings.OPENROUTER_MAX_RETRIES),
    )


def warmup_chat_llm_client() -> None:
    """Melakukan inisialisasi awal klien chat LLM dan CA SSL jika kunci API OpenRouter valid."""
    try:
        get_chat_llm()
    except ExternalServiceError:
        return


async def close_chat_llm_client() -> None:
    """Menutup pool HTTP async chat LLM dan membersihkan cache klien saat shutdown."""
    global _llm_http_client
    _build_chat_llm.cache_clear()
    client: httpx.AsyncClient | None = None
    with _llm_http_lock:
        if _llm_http_client is not None:
            client = _llm_http_client
            _llm_http_client = None
    if client is not None and not client.is_closed:
        await client.aclose()
