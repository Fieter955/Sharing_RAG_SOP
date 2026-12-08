"""Konfigurasi klien embedding melalui endpoint OpenRouter yang kompatibel dengan OpenAI."""

from functools import lru_cache
import threading

import httpx
from langchain_openai import OpenAIEmbeddings

from core.config import settings
from core.exceptions import ExternalServiceError

_embeddings_http_lock = threading.Lock()
_embeddings_http_client: httpx.AsyncClient | None = None


def _get_embeddings_http_client() -> httpx.AsyncClient:
    """Mengambil klien ``httpx.AsyncClient`` bersama untuk pool koneksi embedding OpenRouter.

    Returns:
        Instansi ``httpx.AsyncClient`` dengan batas keep-alive tinggi dan timeout eksplisit.
    """
    global _embeddings_http_client
    with _embeddings_http_lock:
        if _embeddings_http_client is None or _embeddings_http_client.is_closed:
            _embeddings_http_client = httpx.AsyncClient(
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
        return _embeddings_http_client


def validate_openrouter_key() -> str:
    """Memastikan kunci API OpenRouter telah dikonfigurasi secara valid.

    Returns:
        String kunci API OpenRouter yang siap dipakai untuk request.

    Raises:
        ExternalServiceError: Jika kunci API kosong atau masih berupa placeholder bawaan.
    """
    api_key = settings.OPENROUTER_API_KEY.strip()
    if not api_key or api_key == "sk-or-v1-replace-with-your-key":
        raise ExternalServiceError(
            "OPENROUTER_API_KEY belum dikonfigurasi pada berkas .env."
        )
    return api_key


@lru_cache(maxsize=4)
def _build_embeddings_client(
    api_key: str,
    model: str,
    base_url: str,
    timeout: float,
    chunk_size: int,
    max_retries: int,
) -> OpenAIEmbeddings:
    """Membangun dan menyimpan cache instansi ``OpenAIEmbeddings`` untuk berbagi pool HTTP.

    Args:
        api_key: Kunci API OpenRouter tervalidasi.
        model: Nama model embedding pada OpenRouter.
        base_url: URL dasar endpoint OpenRouter.
        timeout: Batas waktu tunggu permintaan HTTP dalam detik.
        chunk_size: Jumlah teks maksimum per batch permintaan embedding.
        max_retries: Jumlah percobaan ulang maksimum saat request gagal sementara.

    Returns:
        Instansi ``OpenAIEmbeddings`` yang dapat digunakan ulang lintas permintaan async.
    """
    return OpenAIEmbeddings(
        model=model,
        base_url=base_url,
        api_key=api_key,
        check_embedding_ctx_length=False,
        chunk_size=chunk_size,
        request_timeout=timeout,
        max_retries=max_retries,
        http_async_client=_get_embeddings_http_client(),
    )


def get_embeddings() -> OpenAIEmbeddings:
    """Mengambil instansi ``OpenAIEmbeddings`` ter-cache yang diarahkan ke OpenRouter.

    Returns:
        Objek ``OpenAIEmbeddings`` siap pakai untuk menghitung vektor teks.

    Raises:
        ExternalServiceError: Jika kunci API OpenRouter belum dikonfigurasi.
    """
    api_key = validate_openrouter_key()
    return _build_embeddings_client(
        api_key=api_key,
        model=settings.OPENROUTER_EMBEDDING_MODEL,
        base_url=settings.OPENROUTER_BASE_URL,
        timeout=settings.EXTERNAL_HTTP_TIMEOUT,
        chunk_size=max(1, settings.EMBEDDING_BATCH_SIZE),
        max_retries=max(0, settings.OPENROUTER_MAX_RETRIES),
    )


def warmup_embeddings_client() -> None:
    """Melakukan inisialisasi awal klien embedding dan CA SSL jika kunci API OpenRouter valid."""
    try:
        get_embeddings()
    except ExternalServiceError:
        return


async def close_embeddings_client() -> None:
    """Menutup pool HTTP async embedding dan membersihkan cache klien saat shutdown."""
    global _embeddings_http_client
    _build_embeddings_client.cache_clear()
    client: httpx.AsyncClient | None = None
    with _embeddings_http_lock:
        if _embeddings_http_client is not None:
            client = _embeddings_http_client
            _embeddings_http_client = None
    if client is not None and not client.is_closed:
        await client.aclose()
