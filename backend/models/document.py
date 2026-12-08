"""Model SQLAlchemy untuk metadata dokumen yang diindeks ke vektor database."""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


def _utc_now() -> datetime:
    """Mengembalikan stempel waktu UTC saat ini dengan zona waktu eksplisit.

    Returns:
        Objek ``datetime`` bertimezone UTC.
    """
    return datetime.now(timezone.utc)


class Document(Base):
    """Representasi tabel ``documents`` untuk mencatat metadata dokumen RAG.

    Attributes:
        id: Primary key dokumen.
        filename: Nama berkas asli yang diunggah oleh admin.
        file_type: Ekstensi berkas yang didukung (``pdf``, ``docx``, atau ``txt``).
        file_size: Ukuran berkas dalam byte.
        chunk_count: Jumlah potongan chunk hasil pemecahan berbasis sub judul.
        headings: Daftar sub judul unik yang berhasil diekstrak dari dokumen.
        uploaded_by: ID pengguna admin pengunggah dokumen.
        created_at: Stempel waktu unggah dan pengindeksan dokumen.
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    headings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    uploaded_by: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
