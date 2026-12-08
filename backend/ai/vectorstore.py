"""Integrasi Qdrant vector database async untuk penyimpanan, pencarian, dan penghapusan chunk."""

import asyncio
import uuid
from weakref import WeakKeyDictionary

import httpx
from qdrant_client import AsyncQdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from ai.embeddings import get_embeddings
from core.config import settings
from core.exceptions import ExternalServiceError
from schemas.chat import SourceChunk

_qdrant_client: AsyncQdrantClient | None = None
_collection_locks: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    WeakKeyDictionary()
)
_collection_ready: bool = False


def _get_collection_lock() -> asyncio.Lock:
    """Mengambil kunci sinkronisasi async untuk mencegah race condition pembuatan koleksi.

    Returns:
        Instansi ``asyncio.Lock`` yang terikat pada event loop aktif.
    """
    loop = asyncio.get_running_loop()
    lock = _collection_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _collection_locks[loop] = lock
    return lock


def get_qdrant_client() -> AsyncQdrantClient:
    """Mengambil instansi tunggal ``AsyncQdrantClient`` yang berbagi koneksi ke Qdrant internal.

    Returns:
        Klien ``AsyncQdrantClient`` yang diarahkan ke ``settings.QDRANT_URL``.
    """
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = AsyncQdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY or None,
            timeout=settings.EXTERNAL_HTTP_TIMEOUT,
            check_compatibility=False,
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=settings.QDRANT_MAX_KEEPALIVE_CONNECTIONS,
                keepalive_expiry=30.0,
            ),
        )
    return _qdrant_client


async def close_qdrant_client() -> None:
    """Menutup koneksi ``AsyncQdrantClient`` bersama dan mereset cache koleksi saat shutdown."""
    global _qdrant_client, _collection_ready
    if _qdrant_client is not None:
        await _qdrant_client.close()
        _qdrant_client = None
    _collection_ready = False
    _collection_locks.clear()


async def ensure_collection(client: AsyncQdrantClient, vector_size: int) -> None:
    """Memastikan koleksi Qdrant dan indeks payload ``document_id`` tersedia secara aman.

    Args:
        client: Klien aktif ``AsyncQdrantClient``.
        vector_size: Dimensi vektor embedding yang digunakan.
    """
    global _collection_ready
    if _collection_ready:
        return

    async with _get_collection_lock():
        if _collection_ready:
            return
        if not await client.collection_exists(settings.QDRANT_COLLECTION):
            try:
                await client.create_collection(
                    collection_name=settings.QDRANT_COLLECTION,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
            except UnexpectedResponse as exc:
                if exc.status_code != 409:
                    raise
            await client.create_payload_index(
                collection_name=settings.QDRANT_COLLECTION,
                field_name="document_id",
                field_schema=PayloadSchemaType.INTEGER,
            )
        _collection_ready = True


async def upsert_document_chunks(
    document_id: int,
    filename: str,
    chunks: list[dict],
) -> None:
    """Menghitung embedding chunk secara async dan menyimpannya ke Qdrant secara bertahap.

    Args:
        document_id: ID dokumen di PostgreSQL untuk mengaitkan titik vektor.
        filename: Nama berkas asli dokumen.
        chunks: Daftar chunk hasil pemotongan berbasis sub judul.

    Raises:
        ExternalServiceError: Jika penghitungan embedding atau penyimpanan Qdrant gagal.
    """
    if not chunks:
        return

    try:
        embeddings_client = get_embeddings()
        texts = [chunk["content"] for chunk in chunks]
        vectors = await embeddings_client.aembed_documents(texts)
        if not vectors:
            raise ExternalServiceError("OpenRouter tidak mengembalikan vektor embedding.")

        client = get_qdrant_client()
        await ensure_collection(client, len(vectors[0]))

        points: list[PointStruct] = []
        for chunk, vector in zip(chunks, vectors):
            point_id = str(uuid.uuid4())
            points.append(
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "document_id": document_id,
                        "filename": filename,
                        "heading": chunk["heading"],
                        "heading_hierarchy": chunk["heading_hierarchy"],
                        "chunk_index": chunk["chunk_index"],
                        "content": chunk["content"],
                    },
                )
            )

        batch_size = max(1, settings.QDRANT_UPSERT_BATCH_SIZE)
        for start in range(0, len(points), batch_size):
            await client.upsert(
                collection_name=settings.QDRANT_COLLECTION,
                points=points[start : start + batch_size],
                wait=True,
            )
    except ExternalServiceError:
        raise
    except Exception as exc:
        raise ExternalServiceError(
            f"Gagal mengindeks chunk dokumen ke Qdrant atau OpenRouter: {exc}"
        ) from exc


async def search_similar_chunks(query: str, top_k: int = 3) -> list[SourceChunk]:
    """Mencari chunk dokumen paling relevan di Qdrant secara async tanpa round-trip berulang.

    Args:
        query: Pertanyaan pengguna yang akan di-embed dan dicocokkan.
        top_k: Jumlah maksimum chunk teratas yang diambil (bawaan 3).

    Returns:
        Daftar ``SourceChunk`` terurut berdasarkan skor kemiripan tertinggi.

    Raises:
        ExternalServiceError: Jika layanan embedding OpenRouter atau Qdrant gagal diakses.
    """
    global _collection_ready
    try:
        client = get_qdrant_client()
        if not _collection_ready:
            if not await client.collection_exists(settings.QDRANT_COLLECTION):
                return []
            _collection_ready = True

        embeddings_client = get_embeddings()
        query_vector = await embeddings_client.aembed_query(query)

        try:
            response = await client.query_points(
                collection_name=settings.QDRANT_COLLECTION,
                query=query_vector,
                limit=top_k,
                with_payload=True,
            )
        except UnexpectedResponse as exc:
            if exc.status_code == 404:
                _collection_ready = False
                return []
            raise

        results: list[SourceChunk] = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                SourceChunk(
                    document_id=int(payload.get("document_id", 0)),
                    filename=str(payload.get("filename", "Dokumen")),
                    heading=str(payload.get("heading", "Umum")),
                    heading_hierarchy=str(payload.get("heading_hierarchy", "Umum")),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    score=round(float(point.score), 4),
                    content=str(payload.get("content", "")),
                )
            )
        return results
    except ExternalServiceError:
        raise
    except Exception as exc:
        raise ExternalServiceError(
            f"Gagal mengambil referensi chunk dari Qdrant: {exc}"
        ) from exc


async def delete_document_chunks(document_id: int) -> None:
    """Menghapus seluruh titik vektor di Qdrant milik satu dokumen secara async.

    Args:
        document_id: ID dokumen yang seluruh vektornya akan dihapus.

    Raises:
        ExternalServiceError: Jika penghapusan di Qdrant mengalami kegagalan.
    """
    try:
        client = get_qdrant_client()
        if not await client.collection_exists(settings.QDRANT_COLLECTION):
            return

        await client.delete(
            collection_name=settings.QDRANT_COLLECTION,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
            wait=True,
        )
    except Exception as exc:
        raise ExternalServiceError(
            f"Gagal menghapus vektor dokumen dari Qdrant: {exc}"
        ) from exc
