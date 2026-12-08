"""Layanan bisnis async untuk unggah, pemotongan sub judul, daftar, dan hapus dokumen RAG."""

from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.chunker import run_chunking_async, split_document_by_subheadings
from ai.vectorstore import delete_document_chunks, upsert_document_chunks
from core.config import settings
from core.exceptions import InvalidArgumentError, NotFoundError
from models.document import Document
from models.user import User

_ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
_UPLOAD_READ_CHUNK_SIZE = 1024 * 1024


class AsyncReadableUpload(Protocol):
    """Protokol objek berkas unggahan async yang mendukung pembacaan bertahap dan penutupan."""

    async def read(self, size: int = -1) -> bytes:
        """Membaca potongan data biner berkas unggahan secara async.

        Args:
            size: Jumlah byte maksimum yang dibaca per pemanggilan.

        Returns:
            Potongan data biner berkas.
        """
        ...

    async def close(self) -> None:
        """Menutup stream berkas unggahan setelah selesai dibaca."""
        ...


async def read_upload_bytes_limited(
    upload: AsyncReadableUpload,
    max_bytes: int | None = None,
) -> bytes:
    """Membaca stream berkas unggahan secara bertahap dengan penolakan dini bila melebihi batas.

    Args:
        upload: Objek unggahan async yang mendukung ``read`` dan ``close``.
        max_bytes: Batas maksimum ukuran berkas dalam byte; bawaan mengikuti konfigurasi.

    Returns:
        Data biner berkas utuh yang ukurannya tervalidasi berada dalam batas aman.

    Raises:
        InvalidArgumentError: Jika berkas kosong atau ukurannya melampaui batas maksimum.
    """
    effective_limit = (
        max_bytes
        if max_bytes is not None
        else settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    )
    buffer = bytearray()
    try:
        while True:
            chunk = await upload.read(_UPLOAD_READ_CHUNK_SIZE)
            if not chunk:
                break
            buffer.extend(chunk)
            if len(buffer) > effective_limit:
                raise InvalidArgumentError(
                    f"Ukuran berkas melebihi batas maksimum {settings.MAX_UPLOAD_SIZE_MB} MB."
                )
    finally:
        await upload.close()

    if not buffer:
        raise InvalidArgumentError("Berkas yang diunggah kosong.")

    return bytes(buffer)


def _extract_unique_headings(chunks: list[dict]) -> list[str]:
    """Mengumpulkan daftar sub judul unik sambil mempertahankan urutan kemunculan.

    Args:
        chunks: Daftar chunk hasil pemotongan berbasis sub judul.

    Returns:
        Daftar string hierarki sub judul unik di dalam dokumen.
    """
    seen: set[str] = set()
    headings: list[str] = []
    for chunk in chunks:
        label = str(chunk.get("heading_hierarchy", "")).strip()
        if label and label not in seen:
            seen.add(label)
            headings.append(label)
    return headings


async def ingest_document(
    file_bytes: bytes,
    filename: str,
    admin_user: User,
    db: AsyncSession,
) -> Document:
    """Memvalidasi, memotong dokumen di worker thread, lalu menyimpan ke PostgreSQL dan Qdrant.

    Menjaga konsistensi atomis: apabila proses embedding atau penyimpanan vektor ke
    Qdrant gagal, entri dokumen pada PostgreSQL dibatalkan secara otomatis.

    Args:
        file_bytes: Data biner berkas dokumen yang diunggah admin.
        filename: Nama berkas asli beserta ekstensinya.
        admin_user: Objek pengguna admin yang mengunggah dokumen.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``Document`` yang telah berhasil tersimpan dan terindeks.

    Raises:
        InvalidArgumentError: Jika nama berkas kosong, format tidak didukung, atau ukuran melebihi batas.
        ExternalServiceError: Jika layanan OpenRouter atau Qdrant gagal memproses vektor.
    """
    safe_filename = Path(filename or "").name.strip()
    if not safe_filename:
        raise InvalidArgumentError("Nama berkas tidak valid.")

    ext = Path(safe_filename).suffix.lower().lstrip(".")
    if ext not in _ALLOWED_EXTENSIONS:
        raise InvalidArgumentError(
            "Format berkas harus berupa .pdf, .docx, atau .txt."
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    file_size = len(file_bytes)
    if file_size == 0:
        raise InvalidArgumentError("Berkas yang diunggah kosong.")
    if file_size > max_bytes:
        raise InvalidArgumentError(
            f"Ukuran berkas melebihi batas maksimum {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    uploader_id = admin_user.id
    if db.in_transaction():
        await db.commit()

    chunks = await run_chunking_async(
        split_document_by_subheadings,
        file_bytes=file_bytes,
        filename=safe_filename,
        file_type=ext,
        max_chunk_chars=settings.CHUNK_MAX_CHARS,
    )
    unique_headings = _extract_unique_headings(chunks)

    document = Document(
        filename=safe_filename,
        file_type=ext,
        file_size=file_size,
        chunk_count=len(chunks),
        headings=unique_headings,
        uploaded_by=uploader_id,
    )
    db.add(document)
    await db.commit()
    document_id = document.id

    try:
        await upsert_document_chunks(
            document_id=document_id,
            filename=safe_filename,
            chunks=chunks,
        )
    except Exception:
        if db.in_transaction():
            await db.rollback()
        stale_document = await db.get(Document, document_id)
        if stale_document is not None:
            await db.delete(stale_document)
            await db.commit()
        raise

    return document


async def list_documents(db: AsyncSession) -> list[Document]:
    """Mengambil seluruh daftar dokumen yang telah diindeks dari yang terbaru secara async.

    Args:
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Daftar objek ``Document`` terurut berdasarkan waktu unggah terbaru.
    """
    result = await db.execute(
        select(Document).order_by(Document.created_at.desc(), Document.id.desc())
    )
    return list(result.scalars().all())


async def delete_document(document_id: int, db: AsyncSession) -> int:
    """Menghapus dokumen dari Qdrant dan basis data PostgreSQL secara async.

    Args:
        document_id: Identifier unik dokumen yang akan dihapus.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        ID dokumen yang telah dihapus.

    Raises:
        NotFoundError: Jika dokumen dengan ID tersebut tidak ditemukan.
        ExternalServiceError: Jika penghapusan titik vektor di Qdrant gagal.
    """
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()
    if document is None:
        raise NotFoundError("Dokumen tidak ditemukan.")

    target_id = document.id
    if db.in_transaction():
        await db.commit()

    await delete_document_chunks(target_id)
    target_document = await db.get(Document, target_id)
    if target_document is not None:
        await db.delete(target_document)
        await db.commit()
    return target_id
