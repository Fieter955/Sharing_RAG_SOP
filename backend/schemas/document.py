"""Skema Pydantic untuk kontrak data unggah dan daftar dokumen terindeks."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    """Skema metadata dokumen yang telah dipotong dan diindeks ke vektor database.

    Attributes:
        id: Identifier unik dokumen di database.
        filename: Nama berkas asli dokumen.
        file_type: Ekstensi berkas (``pdf``, ``docx``, atau ``txt``).
        file_size: Ukuran berkas dalam satuan byte.
        chunk_count: Jumlah total chunk yang dihasilkan dari pemotongan sub judul.
        headings: Daftar sub judul unik yang terdeteksi di dalam dokumen.
        uploaded_by: ID pengguna admin pengunggah dokumen.
        created_at: Waktu dokumen berhasil diunggah dan diindeks.
    """

    id: int
    filename: str
    file_type: str
    file_size: int
    chunk_count: int
    headings: list[str]
    uploaded_by: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    """Skema respons setelah dokumen berhasil diunggah dan diindeks oleh admin.

    Attributes:
        message: Pesan konfirmasi hasil pemrosesan dokumen.
        document: Metadata lengkap dokumen yang baru disimpan.
    """

    message: str
    document: DocumentResponse


class DocumentDeleteResponse(BaseModel):
    """Skema respons konfirmasi penghapusan dokumen beserta vektornya.

    Attributes:
        message: Pesan status penghapusan dokumen.
        deleted_id: ID dokumen yang telah dihapus.
    """

    message: str
    deleted_id: int
