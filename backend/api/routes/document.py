"""Endpoint manajemen dokumen pengetahuan RAG async untuk unggah, daftar, dan hapus."""

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db, require_admin
from models.user import User
from schemas.document import (
    DocumentDeleteResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from services.document import (
    delete_document,
    ingest_document,
    list_documents,
    read_upload_bytes_limited,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Mengunggah berkas PDF, DOCX, atau TXT secara non-blocking untuk diindeks ke Qdrant.

    Endpoint ini hanya dapat diakses oleh pengguna dengan peran ``admin``.

    Args:
        file: Berkas dokumen unggahan dalam format multipart.
        admin_user: Administrator terautentikasi yang mengunggah berkas.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Pesan konfirmasi serta metadata dokumen hasil pemotongan sub judul.
    """
    file_bytes = await read_upload_bytes_limited(file)
    document = await ingest_document(
        file_bytes=file_bytes,
        filename=file.filename or "",
        admin_user=admin_user,
        db=db,
    )
    return {
        "message": (
            f"Dokumen '{document.filename}' berhasil dipotong menjadi "
            f"{document.chunk_count} chunk berdasarkan sub judul."
        ),
        "document": document,
    }


@router.get("/", response_model=list[DocumentResponse])
async def get_documents(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mengambil daftar seluruh dokumen yang sudah terindeks di basis pengetahuan.

    Dapat diakses oleh seluruh pengguna terautentikasi (``admin`` maupun ``user``).

    Args:
        _: Pengguna terautentikasi yang melakukan permintaan.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Daftar metadata dokumen beserta daftar sub judulnya.
    """
    return await list_documents(db)


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def remove_document(
    document_id: int,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Menghapus dokumen beserta seluruh vektor chunk terkait di Qdrant khusus untuk admin.

    Args:
        document_id: ID dokumen yang akan dihapus.
        _: Administrator terautentikasi yang meminta penghapusan.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Konfirmasi penghapusan dokumen beserta ID dokumen yang dihapus.
    """
    deleted_id = await delete_document(document_id, db)
    return {
        "message": "Dokumen dan seluruh vektor chunk terkait berhasil dihapus.",
        "deleted_id": deleted_id,
    }
