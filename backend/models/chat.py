"""Model SQLAlchemy untuk menyimpan sesi percakapan dan pesan tanya jawab RAG."""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


def _utc_now() -> datetime:
    """Mengembalikan stempel waktu UTC saat ini dengan zona waktu eksplisit.

    Returns:
        Objek ``datetime`` bertimezone UTC.
    """
    return datetime.now(timezone.utc)


class ChatSession(Base):
    """Representasi tabel ``chat_sessions`` untuk mengelompokkan riwayat tanya jawab.

    Attributes:
        id: Primary key sesi percakapan.
        user_id: ID pengguna pemilik sesi percakapan.
        title: Judul ringkas sesi yang diambil dari pertanyaan pertama.
        created_at: Waktu pembuatan sesi.
        updated_at: Waktu pembaruan terakhir saat pesan baru ditambahkan.
    """

    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index("ix_chat_sessions_user_updated_id", "user_id", "updated_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )


class ChatMessage(Base):
    """Representasi tabel ``chat_messages`` untuk pesan pengguna dan jawaban LLM.

    Attributes:
        id: Primary key pesan percakapan.
        session_id: ID sesi percakapan induk.
        role: Pengirim pesan (``user`` atau ``assistant``).
        content: Isi teks pertanyaan atau jawaban LLM.
        sources: Daftar referensi chunk sumber (maksimal 3 chunk) untuk balasan LLM.
        created_at: Waktu pembuatan pesan.
    """

    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_session_created_id", "session_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
